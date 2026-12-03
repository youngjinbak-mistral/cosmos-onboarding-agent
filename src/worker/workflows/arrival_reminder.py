from datetime import datetime, timedelta, timezone

from pydantic import BaseModel

import mistralai.workflows as workflows
from mistralai.workflows.plugins.triggers import slack

with workflows.workflow.unsafe.imports_passed_through():
    from worker.activities import (
        ArrivalPick,
        ArrivalPlan,
        Delivery,
        ReminderRequest,
        plan_arrival,
        send_arrival_reminder,
    )
    from worker.messages import ARRIVAL_ACTION_ID

KST = timezone(timedelta(hours=9))


class ArrivalReminderResult(BaseModel):
    plan: ArrivalPlan | None = None
    reminder: Delivery | None = None


@workflows.workflow.define(name="cosmos-onsite-arrival-reminder", execution_timeout=timedelta(days=130))
class CosmosOnsiteArrivalReminder:
    @workflows.workflow.entrypoint
    async def run(self, event: slack.Event) -> ArrivalReminderResult:
        if not isinstance(event, slack.BlockActions):
            return ArrivalReminderResult()
        body = event.body
        action = next((a for a in body.actions if a.action_id == ARRIVAL_ACTION_ID), None)
        container = body.container
        if action is None or not action.selected_date or container is None:
            return ArrivalReminderResult()
        if not body.user.id or not container.channel_id or not container.message_ts:
            return ArrivalReminderResult()
        plan = await plan_arrival(
            ArrivalPick(
                clicker=body.user.id,
                channel=container.channel_id,
                message_ts=container.message_ts,
                block_id=action.block_id or "",
                selected_date=action.selected_date,
                blocks=body.message.blocks if body.message else [],
            )
        )
        if plan.status not in {"scheduled", "immediate"} or not plan.remind_at:
            return ArrivalReminderResult(plan=plan)
        if plan.status == "scheduled":
            delay = datetime.fromisoformat(plan.remind_at) - workflows.workflow.now()
            if delay.total_seconds() > 0:
                await workflows.workflow.sleep(delay, summary="until-day-before-arrival")
        reminder = await send_arrival_reminder(
            ReminderRequest(
                target=plan.target,
                arrival=plan.arrival,
                channel=plan.channel,
                message_ts=plan.message_ts,
                check_current=plan.status == "scheduled",
                is_today=workflows.workflow.now().astimezone(KST).date().isoformat() == plan.arrival,
            )
        )
        return ArrivalReminderResult(plan=plan, reminder=reminder)

