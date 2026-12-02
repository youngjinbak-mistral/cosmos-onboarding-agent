import datetime
import re
import unicodedata
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

import mistralai.workflows as workflows
from mistralai.workflows.client import get_mistral_client

from worker import messages, qa
from worker.config import Settings, load_settings
from worker.notion_api import NotionClient, OnsiteStint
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


class ReminderResult(BaseModel):
    day: str
    reminded: list[Delivery] = Field(default_factory=list)
    unresolved: list[str] = Field(default_factory=list)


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


def _name_key(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", ascii_value.lower())


def _title_name(title: str) -> str:
    return re.split(r"\bon[\s-]?site\b", title, flags=re.IGNORECASE)[0].strip()


async def _resolve_user(slack: SlackClient, stint: OnsiteStint, members: list[dict[str, Any]]) -> str | None:
    for email in stint.assignee_emails:
        user_id = await slack.lookup_by_email(email)
        if user_id:
            return user_id
    wanted = _name_key(_title_name(stint.title))
    if not wanted:
        return None
    matches = []
    for member in members:
        profile = member.get("profile", {})
        names = [member.get("real_name", ""), profile.get("real_name", ""), profile.get("display_name", "")]
        keys = {_name_key(n) for n in names if n}
        keys.discard("")
        if wanted in keys or (len(wanted) >= 3 and any(k.startswith(wanted) for k in keys)):
            matches.append(member.get("id"))
    return matches[0] if len(set(matches)) == 1 else None


def tomorrow_kst(now_utc: datetime.datetime | None = None) -> str:
    now = (now_utc or datetime.datetime.now(datetime.timezone.utc)).astimezone(KST)
    return (now.date() + datetime.timedelta(days=1)).isoformat()


@workflows.activity(start_to_close_timeout=datetime.timedelta(minutes=5), retry_policy_max_attempts=2)
async def send_arrival_reminders(day: str | None) -> ReminderResult:
    settings, slack = _settings_and_slack()
    target_day = day or tomorrow_kst()
    notion = NotionClient(settings.notion_token)
    stints = await notion.stints_starting_on(settings.team_schedule_database_id, target_day)
    result = ReminderResult(day=target_day)
    if not stints:
        return result
    member_ids = await slack.channel_members(settings.channel_id)
    members = [await slack.user_info(uid) for uid in member_ids]
    for stint in stints:
        user_id = await _resolve_user(slack, stint, members)
        if not user_id:
            result.unresolved.append(stint.title)
            await deliver(
                slack,
                settings,
                settings.owner_user_id,
                messages.owner_unresolved_stint(stint.title, stint.start),
            )
            continue
        text, blocks = messages.arrival_reminder(user_id, stint.start, stint.end, settings.owner_user_id)
        result.reminded.append(await deliver(slack, settings, user_id, text, blocks))
    return result
