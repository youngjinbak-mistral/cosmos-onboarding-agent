import datetime
import json
import uuid
from urllib.parse import quote
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
import respx
from temporalio.testing import WorkflowEnvironment

from mistralai.workflows.testing import create_test_worker
from worker import activities, messages
from worker.activities import KST
from worker.workflows.arrival_reminder import CosmosOnsiteArrivalReminder
from worker.workflows.slack_events import CosmosOnsiteSlackEvents

CHANNEL = "C0CM77F4HPT"
OWNER = "U0CC1A4LUPP"

TASK_QUEUE = "test-task-queue"
ACTIVITIES = [
    activities.post_channel_welcome,
    activities.send_onboarding_checklist,
    activities.draft_answer,
    activities.post_answer,
    activities.escalate_question,
    activities.handle_owner_reply,
    activities.plan_arrival,
    activities.send_arrival_reminder,
]


def slack_request(event: dict[str, Any]) -> dict[str, Any]:
    body = {"type": "event_callback", "team_id": "T1", "api_app_id": "A1", "event_id": "Ev1", "event": event}
    return {"method": "POST", "headers": {"content-type": "application/json"}, "body": body, "raw_body": json.dumps(body)}


class SlackMock:
    def __init__(
        self,
        router: respx.MockRouter,
        bots: set[str] | None = None,
        current_blocks: list | None = None,
        parent: dict[str, Any] | None = None,
    ) -> None:
        self.posts: list[dict[str, Any]] = []
        self.parent = parent

        def replies(request: httpx.Request) -> httpx.Response:
            assert request.url.params["include_all_metadata"] == "true"
            return httpx.Response(200, json={"ok": True, "messages": [self.parent] if self.parent else []})

        router.get("https://slack.com/api/conversations.replies").mock(side_effect=replies)
        self.updates: list[dict[str, Any]] = []
        self.current_blocks = current_blocks
        bots = bots or set()

        def update_message(request: httpx.Request) -> httpx.Response:
            payload = json.loads(request.content)
            self.updates.append(payload)
            if self.current_blocks is None:
                self.current_blocks = payload["blocks"]
            return httpx.Response(200, json={"ok": True})

        def history(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"ok": True, "messages": [{"blocks": self.current_blocks or []}]})

        router.post("https://slack.com/api/chat.update").mock(side_effect=update_message)
        router.get("https://slack.com/api/conversations.history").mock(side_effect=history)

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


async def run(env: WorkflowEnvironment, workflow: str, arg: Any) -> dict[str, Any]:
    async with create_test_worker(env, [CosmosOnsiteSlackEvents, CosmosOnsiteArrivalReminder], ACTIVITIES, task_queue=TASK_QUEUE):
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


def block_action(clicker: str, target: str, date: str, blocks: list | None = None) -> dict[str, Any]:
    body = {
        "type": "block_actions",
        "user": {"id": clicker},
        "container": {"type": "message", "channel_id": "D_DM", "message_ts": "171.5"},
        "message": {"type": "message", "ts": "171.5", "blocks": blocks or []},
        "actions": [
            {
                "type": "datepicker",
                "action_id": "cosmos_arrival_date",
                "block_id": f"cosmos_arrival:{target}",
                "selected_date": date,
            }
        ],
    }
    raw = "payload=" + quote(json.dumps(body))
    return {"method": "POST", "headers": {"content-type": "application/x-www-form-urlencoded"}, "body": None, "raw_body": raw}


def in_days(days: int) -> str:
    return (datetime.datetime.now(KST).date() + datetime.timedelta(days=days)).isoformat()


async def test_pick_date_dry_run_sleeps_then_reminds_owner(temporal_env, slack_router) -> None:
    _, checklist = messages.onboarding_checklist("U_NEW", OWNER)
    slack = SlackMock(slack_router)
    arrival = in_days(10)
    result = await run(temporal_env, "cosmos-onsite-arrival-reminder", block_action(OWNER, "U_NEW", arrival, checklist))
    assert result["plan"]["status"] == "scheduled"
    assert messages.arrival_from_blocks(slack.updates[0]["blocks"], "U_NEW") == arrival
    assert len(slack.updates[0]["blocks"]) == len(checklist)
    assert result["reminder"]["delivered_to"] == OWNER and result["reminder"]["target"] == "U_NEW"
    assert "<@U_NEW> (DM)" in slack.posts[0]["text"]


async def test_changed_date_skips_old_reminder(temporal_env, slack_router) -> None:
    newer = [messages.arrival_block("U_NEW", in_days(20))]
    slack = SlackMock(slack_router, current_blocks=newer)
    result = await run(temporal_env, "cosmos-onsite-arrival-reminder", block_action("U_NEW", "U_NEW", in_days(10)))
    assert result["reminder"]["skipped"] == "date changed"
    assert slack.posts == []


async def test_tomorrow_reminds_immediately_live(temporal_env, slack_router, monkeypatch) -> None:
    monkeypatch.setenv("COSMOS_DRY_RUN", "false")
    slack = SlackMock(slack_router)
    result = await run(temporal_env, "cosmos-onsite-arrival-reminder", block_action("U_NEW", "U_NEW", in_days(0)))
    assert result["plan"]["status"] == "immediate"
    assert slack.posts[0]["channel"] == "U_NEW"
    assert "today" in slack.posts[0]["text"]


async def test_other_user_cannot_set_someone_elses_date(temporal_env, slack_router, monkeypatch) -> None:
    monkeypatch.setenv("COSMOS_DRY_RUN", "false")
    slack = SlackMock(slack_router)
    result = await run(temporal_env, "cosmos-onsite-arrival-reminder", block_action("U_OTHER", "U_NEW", in_days(5)))
    assert result["plan"]["status"] == "ignored"
    assert slack.updates == [] and slack.posts == []


async def test_past_date_is_refused(temporal_env, slack_router) -> None:
    slack = SlackMock(slack_router)
    result = await run(temporal_env, "cosmos-onsite-arrival-reminder", block_action("U_NEW", "U_NEW", in_days(-3)))
    assert result["plan"]["status"] == "past"
    assert "already passed" in json.dumps(slack.updates[0]["blocks"])
    assert slack.posts == []


async def test_unknown_question_is_escalated_to_owner(temporal_env, slack_router, monkeypatch) -> None:
    monkeypatch.setenv("COSMOS_DRY_RUN", "false")
    fake = FakeMistral(json.dumps({"answer": "Not in the pack.", "sources": [], "covered": False, "off_topic": False}))
    monkeypatch.setattr(activities, "get_mistral_client", lambda: fake)
    slack = SlackMock(slack_router)
    result = await run(
        temporal_env,
        "cosmos-onsite-slack-events",
        slack_request({"type": "app_mention", "channel": CHANNEL, "user": "U_NEW", "text": "<@UBOT> is there a gym?", "ts": "5.5"}),
    )
    assert result["action"] == "escalated"
    thread_reply, dm = slack.posts
    assert thread_reply["channel"] == CHANNEL and thread_reply["thread_ts"] == "5.5"
    assert "I've asked" in thread_reply["text"] and "Not in the pack." in thread_reply["text"]
    assert dm["channel"] == OWNER
    payload = dm["metadata"]["event_payload"]
    assert dm["metadata"]["event_type"] == messages.PENDING_EVENT_TYPE
    assert payload == {"channel": CHANNEL, "thread_ts": "5.5", "asker": "U_NEW", "question": "is there a gym?", "status": "open"}


async def test_off_topic_is_not_escalated(temporal_env, slack_router, monkeypatch) -> None:
    monkeypatch.setenv("COSMOS_DRY_RUN", "false")
    fake = FakeMistral(json.dumps({"answer": "I can only help...", "sources": [], "covered": False, "off_topic": True}))
    monkeypatch.setattr(activities, "get_mistral_client", lambda: fake)
    slack = SlackMock(slack_router)
    result = await run(
        temporal_env,
        "cosmos-onsite-slack-events",
        slack_request({"type": "app_mention", "channel": CHANNEL, "user": "U_NEW", "text": "<@UBOT> a poem", "ts": "5.6"}),
    )
    assert result["action"] == "answered"
    assert [p["channel"] for p in slack.posts] == [CHANNEL]


def pending_parent(status: str = "open") -> dict[str, Any]:
    _, blocks = messages.pending_question_dm("U_NEW", CHANNEL, "is there a gym?")
    return {
        "ts": "9.1",
        "blocks": blocks,
        "metadata": messages.pending_metadata(CHANNEL, "5.5", "U_NEW", "is there a gym?", status),
    }


def owner_dm_reply(text: str, user: str = OWNER, thread_ts: str = "9.1") -> dict[str, Any]:
    return slack_request(
        {"type": "message", "channel": "D_OWNER", "channel_type": "im", "user": user, "text": text, "ts": "9.9", "thread_ts": thread_ts}
    )


async def test_owner_answer_posts_to_asker_and_commits(temporal_env, slack_router, monkeypatch) -> None:
    monkeypatch.setenv("COSMOS_DRY_RUN", "false")
    monkeypatch.setenv("COSMOS_GITHUB_TOKEN", "ghp-test")
    from worker import knowledge_store
    import base64

    knowledge_store._cache.clear()
    slack = SlackMock(slack_router, parent=pending_parent())
    url = "https://api.github.com/repos/youngjinbak-mistral/cosmos-onboarding-agent/contents/src/worker/knowledge/cosmos_onsite.md"
    slack_router.get(url).mock(
        return_value=httpx.Response(200, json={"content": base64.b64encode(b"## [S1] A\n- a\n").decode(), "sha": "s1"})
    )
    put = slack_router.put(url).mock(
        return_value=httpx.Response(200, json={"commit": {"html_url": "https://github.com/x/commit/1"}})
    )
    result = await run(temporal_env, "cosmos-onsite-slack-events", owner_dm_reply("Yes, 3F, free for tenants."))
    assert result["owner_reply"]["status"] == "answered"
    assert result["owner_reply"]["commit_url"] == "https://github.com/x/commit/1"
    committed = base64.b64decode(json.loads(put.calls[0].request.content)["content"]).decode()
    assert "Q: is there a gym?" in committed and "A: Yes, 3F, free for tenants." in committed
    assert slack.updates[0]["metadata"]["event_payload"]["status"] == "answered"
    thread_answer = next(p for p in slack.posts if p["channel"] == CHANNEL)
    assert thread_answer["thread_ts"] == "5.5" and "Yes, 3F" in thread_answer["text"]
    confirmation = next(p for p in slack.posts if p["channel"] == "D_OWNER")
    assert "commit" in confirmation["text"] and confirmation["thread_ts"] == "9.1"
    knowledge_store._cache.clear()


async def test_owner_answer_without_github_token_still_answers(temporal_env, slack_router, monkeypatch) -> None:
    monkeypatch.setenv("COSMOS_DRY_RUN", "false")
    monkeypatch.delenv("COSMOS_GITHUB_TOKEN", raising=False)
    slack = SlackMock(slack_router, parent=pending_parent())
    result = await run(temporal_env, "cosmos-onsite-slack-events", owner_dm_reply("Yes, 3F."))
    assert result["owner_reply"]["status"] == "answered"
    assert "COSMOS_GITHUB_TOKEN" in result["owner_reply"]["error"]
    assert any(p["channel"] == CHANNEL for p in slack.posts)
    assert ":warning:" in next(p for p in slack.posts if p["channel"] == "D_OWNER")["text"]


async def test_owner_forwarded_reply_with_attachment_is_accepted(temporal_env, slack_router, monkeypatch) -> None:
    monkeypatch.setenv("COSMOS_DRY_RUN", "false")
    monkeypatch.setenv("COSMOS_GITHUB_TOKEN", "ghp-test")
    from worker import knowledge_store
    import base64

    knowledge_store._cache.clear()
    slack = SlackMock(slack_router, parent=pending_parent())
    url = "https://api.github.com/repos/youngjinbak-mistral/cosmos-onboarding-agent/contents/src/worker/knowledge/cosmos_onsite.md"
    slack_router.get(url).mock(
        return_value=httpx.Response(200, json={"content": base64.b64encode(b"## [S1] A\n- a\n").decode(), "sha": "s1"})
    )
    put = slack_router.put(url).mock(
        return_value=httpx.Response(200, json={"commit": {"html_url": "https://github.com/x/commit/1"}})
    )
    event = {
        "type": "message",
        "subtype": "message_forwarded",
        "channel": "D_OWNER",
        "channel_type": "im",
        "user": OWNER,
        "text": "Yes, add it. <https://example.com|link>",
        "ts": "9.9",
        "thread_ts": "9.1",
        "attachments": [{"text": "KKB laptop setup: log in once to IAM, Wiki, Jira, G Suite; open the project Drive folder."}],
    }
    result = await run(temporal_env, "cosmos-onsite-slack-events", slack_request(event))
    assert result["action"] == "owner_reply"
    assert result["owner_reply"]["status"] == "answered"
    committed = base64.b64decode(json.loads(put.calls[0].request.content)["content"]).decode()
    assert "KKB laptop setup" in committed
    thread_answer = next(p for p in slack.posts if p["channel"] == CHANNEL)
    assert "KKB laptop setup" in thread_answer["text"]
    knowledge_store._cache.clear()


async def test_owner_reply_to_unknown_thread_posts_note(temporal_env, slack_router, monkeypatch) -> None:
    monkeypatch.setenv("COSMOS_DRY_RUN", "false")
    slack = SlackMock(slack_router, parent={"ts": "9.1", "blocks": [], "metadata": {"event_type": "something_else"}})
    result = await run(temporal_env, "cosmos-onsite-slack-events", owner_dm_reply("hello"))
    assert result["owner_reply"]["status"] == "ignored: not a pending question"
    assert any("couldn't link" in p["text"] for p in slack.posts if p["channel"] == "D_OWNER")


async def test_owner_skip(temporal_env, slack_router, monkeypatch) -> None:
    monkeypatch.setenv("COSMOS_DRY_RUN", "false")
    slack = SlackMock(slack_router, parent=pending_parent())
    result = await run(temporal_env, "cosmos-onsite-slack-events", owner_dm_reply("skip"))
    assert result["owner_reply"]["status"] == "skipped"
    assert slack.posts == []
    assert slack.updates[0]["metadata"]["event_payload"]["status"] == "skipped"


async def test_owner_reply_ignored_when_closed_not_pending_or_not_owner(temporal_env, slack_router, monkeypatch) -> None:
    monkeypatch.setenv("COSMOS_DRY_RUN", "false")
    slack = SlackMock(slack_router, parent=pending_parent("answered"))
    closed = await run(temporal_env, "cosmos-onsite-slack-events", owner_dm_reply("again"))
    assert closed["owner_reply"]["status"] == "ignored: already closed"
    slack.parent = {"ts": "9.1", "blocks": []}
    other = await run(temporal_env, "cosmos-onsite-slack-events", owner_dm_reply("hi"))
    assert other["owner_reply"]["status"] == "ignored: not a pending question"
    stranger = await run(temporal_env, "cosmos-onsite-slack-events", owner_dm_reply("hi", user="U_X"))
    assert stranger["owner_reply"]["status"] == "ignored: not the owner"
    top_level = await run(temporal_env, "cosmos-onsite-slack-events", owner_dm_reply("hi", thread_ts="9.9"))
    assert top_level["action"] == "ignored"
    assert slack.updates == []


async def test_model_failure_gets_a_busy_reply_not_silence(temporal_env, slack_router, monkeypatch) -> None:
    monkeypatch.setenv("COSMOS_DRY_RUN", "false")

    async def rate_limited(**_: Any) -> Any:
        raise RuntimeError("429 Too Many Requests")

    monkeypatch.setattr(activities, "get_mistral_client", lambda: SimpleNamespace(chat=SimpleNamespace(complete_async=rate_limited)))
    slack = SlackMock(slack_router)
    result = await run(
        temporal_env,
        "cosmos-onsite-slack-events",
        slack_request({"type": "app_mention", "channel": CHANNEL, "user": "U_NEW", "text": "<@UBOT> hotel?", "ts": "7.7"}),
    )
    assert result["action"] == "answered"
    assert slack.posts[0]["thread_ts"] == "7.7" and "too many requests" in slack.posts[0]["text"]
