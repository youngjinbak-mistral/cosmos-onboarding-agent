from datetime import timedelta

from pydantic import BaseModel

import mistralai.workflows as workflows
from mistralai.workflows.plugins.triggers import slack

with workflows.workflow.unsafe.imports_passed_through():
    from worker.activities import (
        Delivery,
        QuestionInput,
        ReplyInput,
        draft_answer,
        post_answer,
        post_channel_welcome,
        send_onboarding_checklist,
    )


class SlackEventResult(BaseModel):
    action: str
    deliveries: list[Delivery] = []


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
                draft = await draft_answer(question)
                delivery = await post_answer(
                    ReplyInput(
                        channel=message.channel,
                        thread_ts=message.thread_ts or message.ts,
                        user=message.user,
                        reply=draft.reply,
                    )
                )
                return SlackEventResult(action="answered", deliveries=[delivery])
            case _:
                return SlackEventResult(action="ignored")
