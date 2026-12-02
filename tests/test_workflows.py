import json
import uuid
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
import respx
from temporalio.testing import WorkflowEnvironment

from mistralai.workflows.testing import create_test_worker
from worker import activities
from worker.workflows.arrival_reminders import CosmosOnsiteArrivalReminders
from worker.workflows.slack_events import CosmosOnsiteSlackEvents

CHANNEL = "C0CM77F4HPT"
OWNER = "U0CC1A4LUPP"

TASK_QUEUE = "test-task-queue"
ACTIVITIES = [
    activities.post_channel_welcome,
    activities.send_onboarding_checklist,
    activities.draft_answer,
    activities.post_answer,
    activities.send_arrival_reminders,
]


def slack_request(event: dict[str, Any]) -> dict[str, Any]:
    body = {"type": "event_callback", "team_id": "T1", "api_app_id": "A1", "event_id": "Ev1", "event": event}
    return {"method": "POST", "headers": {"content-type": "application/json"}, "body": body, "raw_body": json.dumps(body)}


class SlackMock:
    def __init__(self, router: respx.MockRouter, bots: set[str] | None = None) -> None:
        self.posts: list[dict[str, Any]] = []
        bots = bots or set()

        def post_message(request: httpx.Request) -> httpx.Response:
            payload = json.loads(request.content)
            self.posts.append(payload)
            return httpx.Response(200, json={"ok": True, "ts": f"17000.{len(self.posts)}"})

        def user_info(request: httpx.Request) -> httpx.Response:
            uid = request.url.params["user"]
            names = {"U_HAI": "Hai Jin Shin", "U_NEW": "New Joiner"}
            return httpx.Response(
                200,
                json={"ok": True, "user": {"id": uid, "is_bot": uid in bots, "real_name": names.get(uid, uid), "profile": {}}},
            )

        router.post("https://slack.com/api/chat.postMessage").mock(side_effect=post_message)
        router.get("https://slack.com/api/users.info").mock(side_effect=user_info)
        router.get("https://slack.com/api/users.lookupByEmail").mock(
            return_value=httpx.Response(200, json={"ok": False, "error": "users_not_found"})
        )
        router.get("https://slack.com/api/conversations.members").mock(
            return_value=httpx.Response(200, json={"ok": True, "members": ["U_HAI", OWNER], "response_metadata": {}})
        )


async def run(env: WorkflowEnvironment, workflow: str, arg: Any) -> dict[str, Any]:
    async with create_test_worker(env, [CosmosOnsiteSlackEvents, CosmosOnsiteArrivalReminders], ACTIVITIES, task_queue=TASK_QUEUE):
        return await env.client.execute_workflow(workflow, arg, id=str(uuid.uuid4()), task_queue=TASK_QUEUE)


@pytest.fixture
def slack_router():
    with respx.mock(assert_all_called=False) as router:
        yield router


async def test_join_in_dry_run_only_messages_owner(temporal_env: WorkflowEnvironment, slack_router) -> None:
    slack = SlackMock(slack_router)
    result = await run(
        temporal_env,
        "cosmos-onsite-slack-events",
        slack_request({"type": "member_joined_channel", "channel": CHANNEL, "user": "U_NEW"}),
    )
    assert result["action"] == "onboarded"
    assert [p["channel"] for p in slack.posts] == [OWNER, OWNER]
    assert "[DRY RUN]" in slack.posts[0]["text"] and f"<#{CHANNEL}>" in slack.posts[0]["text"]
    assert "<@U_NEW> (DM)" in slack.posts[1]["text"]
    assert any("Regular KKB ID" in json.dumps(b) for b in slack.posts[1]["blocks"])


async def test_join_live_posts_to_channel_and_dm(temporal_env, slack_router, monkeypatch) -> None:
    monkeypatch.setenv("COSMOS_DRY_RUN", "false")
    slack = SlackMock(slack_router)
    await run(
        temporal_env,
        "cosmos-onsite-slack-events",
        slack_request({"type": "member_joined_channel", "channel": CHANNEL, "user": "U_NEW"}),
    )
    assert [p["channel"] for p in slack.posts] == [CHANNEL, "U_NEW"]


async def test_join_other_channel_or_bot_is_ignored(temporal_env, slack_router) -> None:
    slack = SlackMock(slack_router, bots={"U_BOT"})
    await run(
        temporal_env,
        "cosmos-onsite-slack-events",
        slack_request({"type": "member_joined_channel", "channel": "C_OTHER", "user": "U_NEW"}),
    )
    await run(
        temporal_env,
        "cosmos-onsite-slack-events",
        slack_request({"type": "member_joined_channel", "channel": CHANNEL, "user": "U_BOT"}),
    )
    assert slack.posts == []


class FakeMistral:
    def __init__(self, content: str) -> None:
        self.calls: list[dict[str, Any]] = []
        self.chat = SimpleNamespace(complete_async=self._complete)
        self.content = content

    async def _complete(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self.content))])


async def test_mention_answers_in_thread_live(temporal_env, slack_router, monkeypatch) -> None:
    monkeypatch.setenv("COSMOS_DRY_RUN", "false")
    fake = FakeMistral(json.dumps({"answer": "Tell <@U0CC1A4LUPP> one day ahead.", "sources": ["S5"], "covered": True}))
    monkeypatch.setattr(activities, "get_mistral_client", lambda: fake)
    slack = SlackMock(slack_router)
    result = await run(
        temporal_env,
        "cosmos-onsite-slack-events",
        slack_request({"type": "app_mention", "channel": CHANNEL, "user": "U_NEW", "text": "<@UBOT> can I bring my laptop?", "ts": "1.1"}),
    )
    assert result["action"] == "answered"
    assert slack.posts[0]["channel"] == CHANNEL and slack.posts[0]["thread_ts"] == "1.1"
    assert "Source: Cosmos onboarding pack" in slack.posts[0]["text"]
    assert fake.calls[0]["messages"][1]["content"] == "can I bring my laptop?"
    assert "knowledge_pack" in fake.calls[0]["messages"][0]["content"]


async def test_mention_from_bot_is_ignored(temporal_env, slack_router, monkeypatch) -> None:
    fake = FakeMistral("{}")
    monkeypatch.setattr(activities, "get_mistral_client", lambda: fake)
    slack = SlackMock(slack_router)
    result = await run(
        temporal_env,
        "cosmos-onsite-slack-events",
        slack_request({"type": "app_mention", "channel": CHANNEL, "bot_id": "B1", "text": "<@UBOT> hi", "ts": "1.2"}),
    )
    assert result["action"].startswith("ignored")
    assert slack.posts == [] and fake.calls == []


def notion_page(title: str, start: str, emails: list[str]) -> dict[str, Any]:
    return {
        "id": title,
        "properties": {
            "Name": {"type": "title", "title": [{"plain_text": title}]},
            "Date": {"type": "date", "date": {"start": start, "end": "2027-04-30"}},
            "Team": {"type": "select", "select": None},
            "Assign": {"type": "people", "people": [{"person": {"email": e}} for e in emails]},
        },
    }


async def test_arrival_reminders_dry_run(temporal_env, slack_router) -> None:
    slack = SlackMock(slack_router)
    slack_router.post("https://api.notion.com/v1/databases/41a6ba59a7fe808aafcfdc56de272d21/query").mock(
        return_value=httpx.Response(
            200,
            json={"results": [notion_page("Haijin on site", "2026-12-07", []), notion_page("Mystery on site", "2026-12-07", [])]},
        )
    )
    result = await run(temporal_env, "cosmos-onsite-arrival-reminders", {"day": "2026-12-07"})
    assert result["day"] == "2026-12-07"
    assert [r["target"] for r in result["reminded"]] == ["U_HAI"]
    assert result["unresolved"] == ["Mystery on site"]
    assert all(p["channel"] == OWNER for p in slack.posts)
    assert "<@U_HAI> (DM)" in slack.posts[0]["text"]
