from pydantic import BaseModel

import mistralai.workflows as workflows

with workflows.workflow.unsafe.imports_passed_through():
    from worker.activities import ReminderResult, send_arrival_reminders


class ArrivalRemindersInput(BaseModel):
    day: str | None = None


@workflows.workflow.define(name="cosmos-onsite-arrival-reminders")
class CosmosOnsiteArrivalReminders:
    @workflows.workflow.entrypoint
    async def run(self, input: ArrivalRemindersInput) -> ReminderResult:
        return await send_arrival_reminders(input.day)
