from datetime import timedelta

from pydantic import BaseModel

import mistralai.workflows as workflows
from mistralai.workflows.plugins.triggers import slack

with workflows.workflow.unsafe.imports_passed_through():
    from worker.activities import (
        Delivery,
        DraftAnswer,
        EscalateInput,
        OwnerReply,
        OwnerReplyResult,
        QuestionInput,
        ReplyInput,
        draft_answer,
        escalate_question,
        handle_owner_reply,
        post_answer,
        post_channel_welcome,
        send_onboarding_checklist,
    )


BUSY_REPLY = "Sorry, I couldn't answer just now (I'm getting too many requests). Please ask me again in a minute."


def message_text(message: slack.SlackMessage) -> str:
    parts = [(message.text or "").strip()]
    for attachment in message.attachments:
        content = str(attachment.get("text") or attachment.get("fallback") or "").strip()
        if content:
            parts.append(content)
    return "\n".join(part for part in parts if part)


class SlackEventResult(BaseModel):
    action: str
    deliveries: list[Delivery] = []
    owner_reply: OwnerReplyResult | None = None


@workflows.workflow.define(name="cosmos-onsite-slack-events", execution_timeout=timedelta(minutes=15))
class CosmosOnsiteSlackEvents:
    @workflows.workflow.entrypoint
    async def run(self, event: slack.Event) -> SlackEventResult:
        match event:
            case slack.MemberJoined(body=body):
                channel = body.event.channel or ""
                user = body.event.user or ""
                if not channel or not user:
                    return SlackEventResult(action="ignored: incomplete join event")
                welcome = await post_channel_welcome(channel, user)
                checklist = await send_onboarding_checklist(channel, user)
                return SlackEventResult(action="onboarded", deliveries=[welcome, checklist])
            case slack.AppMentioned(body=body):
                message = body.event
                if message.bot_id or not message.user or not message.channel or not message.ts:
                    return SlackEventResult(action="ignored: bot or incomplete mention")
                question = QuestionInput(
                    channel=message.channel,
                    user=message.user,
                    text=message.text or "",
                    ts=message.ts,
                    thread_ts=message.thread_ts,
                )
                try:
                    draft = await draft_answer(question)
                except Exception:
                    draft = DraftAnswer(reply=BUSY_REPLY, covered=True)
                thread_ts = message.thread_ts or message.ts
                if draft.needs_owner:
                    escalated = await escalate_question(
                        EscalateInput(
                            channel=message.channel,
                            thread_ts=thread_ts,
                            asker=message.user,
                            question=draft.question,
                            draft=draft.reply,
                        )
                    )
                    return SlackEventResult(action="escalated", deliveries=[escalated])
                delivery = await post_answer(
                    ReplyInput(
                        channel=message.channel,
                        thread_ts=thread_ts,
                        user=message.user,
                        reply=draft.reply,
                    )
                )
                return SlackEventResult(action="answered", deliveries=[delivery])
            case slack.MessagePosted(body=body) | slack.MessageOther(body=body):
                message = body.event
                is_thread_reply = bool(message.thread_ts) and message.thread_ts != message.ts
                if (
                    message.channel_type != "im"
                    or message.bot_id
                    or not message.user
                    or not message.channel
                    or not is_thread_reply
                ):
                    return SlackEventResult(action="ignored")
                result = await handle_owner_reply(
                    OwnerReply(
                        dm_channel=message.channel,
                        thread_ts=message.thread_ts or "",
                        user=message.user,
                        text=message_text(message),
                    )
                )
                return SlackEventResult(action="owner_reply", owner_reply=result)
            case _:
                return SlackEventResult(action="ignored")
