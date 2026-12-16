import datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from pydantic import BaseModel, Field

import mistralai.workflows as workflows
from mistralai.workflows.client import get_mistral_client

from worker import knowledge_store, messages, qa
from worker.config import Settings, load_settings
from worker.slack_api import SlackClient, SlackError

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
    needs_owner: bool = False
    question: str = ""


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


@workflows.activity(
    start_to_close_timeout=datetime.timedelta(minutes=2),
    retry_policy_max_attempts=6,
    retry_policy_backoff_coefficient=2.0,
)
async def draft_answer(question: QuestionInput) -> DraftAnswer:
    settings = load_settings()
    text = qa.clean_question(question.text)
    if not text:
        return DraftAnswer(
            reply="Hi! Ask me anything about Cosmos on-site work: KKB badge and laptops, KakaoTalk, location, hotel, travel and expenses.",
            covered=True,
        )
    knowledge = await knowledge_store.load_knowledge(knowledge_source(settings))
    client = get_mistral_client()
    response = await client.chat.complete_async(
        model=settings.qa_model,
        temperature=0.1,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": qa.system_prompt(knowledge)},
            {"role": "user", "content": text},
        ],
    )
    raw = response.choices[0].message.content if response.choices else ""
    answer = qa.parse_answer(raw if isinstance(raw, str) else "", settings.owner_user_id)
    return DraftAnswer(
        reply=qa.format_reply(answer, knowledge),
        covered=answer.covered,
        sources=answer.sources,
        needs_owner=answer.needs_owner,
        question=text,
    )


class EscalateInput(BaseModel):
    channel: str
    thread_ts: str
    asker: str
    question: str
    draft: str = ""


@workflows.activity(retry_policy_max_attempts=3)
async def escalate_question(request: EscalateInput) -> Delivery:
    settings, slack = _settings_and_slack()
    if request.channel != settings.channel_id:
        return Delivery(target=request.channel, delivered_to="", dry_run=settings.dry_run, skipped="other channel")
    await deliver(
        slack,
        settings,
        request.channel,
        messages.unknown_question_reply(request.asker, settings.owner_user_id, request.draft),
        thread_ts=request.thread_ts,
        target_label=f"<#{request.channel}> (thread reply)",
    )
    text, blocks = messages.pending_question_dm(request.asker, request.channel, request.question)
    metadata = messages.pending_metadata(request.channel, request.thread_ts, request.asker, request.question)
    ts = await slack.post_message(settings.owner_user_id, text, blocks=blocks, metadata=metadata)
    return Delivery(target=settings.owner_user_id, delivered_to=settings.owner_user_id, dry_run=settings.dry_run, ts=ts)


class OwnerReply(BaseModel):
    dm_channel: str
    thread_ts: str
    user: str
    text: str


class OwnerReplyResult(BaseModel):
    status: str
    commit_url: str | None = None
    error: str | None = None


@workflows.activity(retry_policy_max_attempts=2)
async def handle_owner_reply(reply: OwnerReply) -> OwnerReplyResult:
    settings, slack = _settings_and_slack()
    if reply.user != settings.owner_user_id:
        return OwnerReplyResult(status="ignored: not the owner")
    parent = await slack.thread_parent(reply.dm_channel, reply.thread_ts)
    metadata = (parent or {}).get("metadata") or {}
    if metadata.get("event_type") != messages.PENDING_EVENT_TYPE:
        await slack.post_message(
            reply.dm_channel,
            "I couldn't link this reply to an open question, so I ignored it.",
            thread_ts=reply.thread_ts,
        )
        return OwnerReplyResult(status="ignored: not a pending question")
    payload = metadata.get("event_payload") or {}
    if payload.get("status") != "open":
        await slack.post_message(
            reply.dm_channel,
            "This question is already closed. To change the answer, edit the onboarding pack on GitHub.",
            thread_ts=reply.thread_ts,
        )
        return OwnerReplyResult(status="ignored: already closed")
    answer = reply.text.strip()
    if not answer:
        return OwnerReplyResult(status="ignored: empty")
    question = str(payload.get("question", ""))
    channel = str(payload.get("channel", ""))
    asker = str(payload.get("asker", ""))
    blocks = parent.get("blocks", []) if parent else []
    if answer.lower().strip(" .!") in messages.SKIP_WORDS:
        await slack.update_message(
            reply.dm_channel,
            reply.thread_ts,
            "Question skipped",
            messages.pending_status_blocks(blocks, ":no_entry_sign: Skipped."),
            metadata=messages.pending_metadata(channel, str(payload.get("thread_ts", "")), asker, question, "skipped"),
        )
        return OwnerReplyResult(status="skipped")
    original_thread = str(payload.get("thread_ts", ""))
    await slack.update_message(
        reply.dm_channel,
        reply.thread_ts,
        "Question answered",
        messages.pending_status_blocks(blocks, ":white_check_mark: Answered."),
        metadata=messages.pending_metadata(channel, original_thread, asker, question, "answered"),
    )
    commit_url: str | None = None
    errors: list[str] = []
    try:
        commit_url = await knowledge_store.commit_learned_answer(
            knowledge_source(settings), question, answer, today_kst()
        )
    except (knowledge_store.KnowledgeStoreError, httpx.HTTPError) as exc:
        errors.append(f"onboarding pack: {exc}")
    try:
        await deliver(
            slack,
            settings,
            channel,
            messages.answer_in_thread(asker, settings.owner_user_id, answer),
            thread_ts=original_thread,
            target_label=f"<#{channel}> (thread reply)",
        )
    except (SlackError, httpx.HTTPError) as exc:
        errors.append(f"thread reply: {exc}")
    error = "; ".join(errors) or None
    await slack.post_message(reply.dm_channel, messages.owner_confirmation(commit_url, error), thread_ts=reply.thread_ts)
    return OwnerReplyResult(status="answered", commit_url=commit_url, error=error)


def knowledge_source(settings: Settings) -> knowledge_store.KnowledgeSource:
    return knowledge_store.KnowledgeSource(
        token=settings.github_token,
        repo=settings.github_repo,
        path=settings.knowledge_path,
        branch=settings.knowledge_branch,
    )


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
