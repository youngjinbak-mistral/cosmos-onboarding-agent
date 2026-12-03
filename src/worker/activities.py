import datetime
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

import mistralai.workflows as workflows
from mistralai.workflows.client import get_mistral_client

from worker import messages, qa
from worker.config import Settings, load_settings
from worker.slack_api import SlackClient

KST = ZoneInfo("Asia/Seoul")


class Delivery(BaseModel):
    target: str
    delivered_to: str
    dry_run: bool
    ts: str = ""
    skipped: str | None = None


class QuestionInput(BaseModel):
    channel: str
    user: str
    text: str
    ts: str
    thread_ts: str | None = None


class DraftAnswer(BaseModel):
    reply: str
    covered: bool
    sources: list[str] = Field(default_factory=list)


class ReplyInput(BaseModel):
    channel: str
    thread_ts: str
    user: str
    reply: str


async def deliver(
    slack: SlackClient,
    settings: Settings,
    target: str,
    text: str,
    blocks: list[dict[str, Any]] | None = None,
    thread_ts: str | None = None,
    target_label: str | None = None,
) -> Delivery:
    if settings.dry_run:
        label = target_label or (f"<#{target}>" if target.startswith("C") else f"<@{target}> (DM)")
        wrapped = messages.dry_run_wrapper(label, text)
        dry_blocks = [{"type": "section", "text": {"type": "mrkdwn", "text": wrapped}}, *(blocks or [])]
        ts = await slack.post_message(settings.dry_run_user_id, wrapped, blocks=dry_blocks)
        return Delivery(target=target, delivered_to=settings.dry_run_user_id, dry_run=True, ts=ts)
    ts = await slack.post_message(target, text, blocks=blocks, thread_ts=thread_ts)
    return Delivery(target=target, delivered_to=target, dry_run=False, ts=ts)


def _settings_and_slack() -> tuple[Settings, SlackClient]:
    settings = load_settings()
    return settings, SlackClient(settings.slack_bot_token)


@workflows.activity(retry_policy_max_attempts=3)
async def post_channel_welcome(channel: str, user: str) -> Delivery:
    settings, slack = _settings_and_slack()
    if channel != settings.channel_id:
        return Delivery(target=channel, delivered_to="", dry_run=settings.dry_run, skipped="other channel")
    info = await slack.user_info(user)
    if info.get("is_bot") or info.get("deleted"):
        return Delivery(target=channel, delivered_to="", dry_run=settings.dry_run, skipped="bot or deleted user")
    return await deliver(slack, settings, channel, messages.channel_welcome(user))


@workflows.activity(retry_policy_max_attempts=3)
async def send_onboarding_checklist(channel: str, user: str) -> Delivery:
    settings, slack = _settings_and_slack()
    if channel != settings.channel_id:
        return Delivery(target=user, delivered_to="", dry_run=settings.dry_run, skipped="other channel")
    info = await slack.user_info(user)
    if info.get("is_bot") or info.get("deleted"):
        return Delivery(target=user, delivered_to="", dry_run=settings.dry_run, skipped="bot or deleted user")
    text, blocks = messages.onboarding_checklist(user, settings.owner_user_id)
    return await deliver(slack, settings, user, text, blocks)


@workflows.activity(start_to_close_timeout=datetime.timedelta(minutes=2), retry_policy_max_attempts=3)
async def draft_answer(question: QuestionInput) -> DraftAnswer:
    settings = load_settings()
    text = qa.clean_question(question.text)
    if not text:
        return DraftAnswer(
            reply="Hi! Ask me anything about Cosmos on-site work: KKB badge and laptops, KakaoTalk, location, hotel, travel and expenses.",
            covered=True,
        )
    client = get_mistral_client()
    response = await client.chat.complete_async(
        model=settings.qa_model,
        temperature=0.1,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": qa.system_prompt()},
            {"role": "user", "content": text},
        ],
    )
    raw = response.choices[0].message.content if response.choices else ""
    answer = qa.parse_answer(raw if isinstance(raw, str) else "", settings.owner_user_id)
    return DraftAnswer(reply=qa.format_reply(answer), covered=answer.covered, sources=answer.sources)


@workflows.activity(retry_policy_max_attempts=3)
async def post_answer(reply: ReplyInput) -> Delivery:
    settings, slack = _settings_and_slack()
    if reply.channel != settings.channel_id:
        return Delivery(target=reply.channel, delivered_to="", dry_run=settings.dry_run, skipped="other channel")
    text = f"<@{reply.user}> {reply.reply}"
    return await deliver(
        slack,
        settings,
        reply.channel,
        text,
        thread_ts=reply.thread_ts,
        target_label=f"<#{reply.channel}> (thread reply)",
    )


MAX_DAYS_AHEAD = 120
REMIND_HOUR_KST = 18


class ArrivalPick(BaseModel):
    clicker: str
    channel: str
    message_ts: str
    block_id: str
    selected_date: str
    blocks: list[dict[str, Any]] = Field(default_factory=list)


class ArrivalPlan(BaseModel):
    status: str
    target: str = ""
    arrival: str = ""
    remind_at: str | None = None
    channel: str = ""
    message_ts: str = ""


class ReminderRequest(BaseModel):
    target: str
    arrival: str
    channel: str
    message_ts: str
    check_current: bool
    is_today: bool = False


def today_kst(now_utc: datetime.datetime | None = None) -> datetime.date:
    return (now_utc or datetime.datetime.now(datetime.timezone.utc)).astimezone(KST).date()


def plan_for(arrival: datetime.date, now_utc: datetime.datetime) -> tuple[str, datetime.datetime | None]:
    today = today_kst(now_utc)
    if arrival < today:
        return "past", None
    if arrival > today + datetime.timedelta(days=MAX_DAYS_AHEAD):
        return "too_far", None
    remind_at = datetime.datetime.combine(
        arrival - datetime.timedelta(days=1), datetime.time(REMIND_HOUR_KST), tzinfo=KST
    ).astimezone(datetime.timezone.utc)
    if remind_at <= now_utc:
        return "immediate", remind_at
    return "scheduled", remind_at


def arrival_note(status: str, remind_at: datetime.datetime | None) -> str:
    if status == "too_far":
        return f"That's more than {MAX_DAYS_AHEAD} days away. Pick it again closer to the date."
    remind_on = remind_at.astimezone(KST).date().isoformat() if remind_at else None
    return messages.arrival_note(remind_on, status)


@workflows.activity(retry_policy_max_attempts=3)
async def plan_arrival(pick: ArrivalPick) -> ArrivalPlan:
    settings, slack = _settings_and_slack()
    if not pick.block_id.startswith(messages.ARRIVAL_BLOCK_PREFIX):
        return ArrivalPlan(status="ignored")
    target = pick.block_id.removeprefix(messages.ARRIVAL_BLOCK_PREFIX)
    allowed = pick.clicker == target or (settings.dry_run and pick.clicker == settings.dry_run_user_id)
    if not allowed:
        return ArrivalPlan(status="ignored", target=target)
    try:
        arrival = datetime.date.fromisoformat(pick.selected_date)
    except ValueError:
        return ArrivalPlan(status="ignored", target=target)
    now = datetime.datetime.now(datetime.timezone.utc)
    status, remind_at = plan_for(arrival, now)
    keep = status in {"scheduled", "immediate"}
    block = messages.arrival_block(target, arrival.isoformat() if keep else None, arrival_note(status, remind_at))
    if not keep:
        block["text"]["text"] = f"*6. When is your first on-site day?* {arrival_note(status, remind_at)}"
    blocks = messages.replace_arrival_block(pick.blocks, block) if pick.blocks else [block]
    await slack.update_message(pick.channel, pick.message_ts, "Your Cosmos on-site checklist", blocks)
    return ArrivalPlan(
        status=status,
        target=target,
        arrival=arrival.isoformat(),
        remind_at=remind_at.isoformat() if remind_at else None,
        channel=pick.channel,
        message_ts=pick.message_ts,
    )


@workflows.activity(retry_policy_max_attempts=3)
async def send_arrival_reminder(request: ReminderRequest) -> Delivery:
    settings, slack = _settings_and_slack()
    if request.check_current:
        message = await slack.get_message(request.channel, request.message_ts)
        current = messages.arrival_from_blocks((message or {}).get("blocks", []), request.target)
        if current != request.arrival:
            return Delivery(target=request.target, delivered_to="", dry_run=settings.dry_run, skipped="date changed")
    text, blocks = messages.arrival_reminder(request.target, request.arrival, settings.owner_user_id, request.is_today)
    return await deliver(slack, settings, request.target, text, blocks)
