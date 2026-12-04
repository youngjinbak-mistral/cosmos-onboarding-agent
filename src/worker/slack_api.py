from typing import Any

import httpx

SLACK_API = "https://slack.com/api"


class SlackError(RuntimeError):
    pass


class SlackClient:
    def __init__(self, token: str, http: httpx.AsyncClient | None = None) -> None:
        if not token:
            raise SlackError("COSMOS_SLACK_BOT_TOKEN is not set")
        self._token = token
        self._http = http

    async def _call(self, method: str, payload: dict[str, Any], use_get: bool = False) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self._token}"}
        client = self._http or httpx.AsyncClient(timeout=30)
        try:
            if use_get:
                response = await client.get(f"{SLACK_API}/{method}", params=payload, headers=headers)
            else:
                response = await client.post(
                    f"{SLACK_API}/{method}",
                    json=payload,
                    headers={**headers, "Content-Type": "application/json; charset=utf-8"},
                )
        finally:
            if self._http is None:
                await client.aclose()
        response.raise_for_status()
        data = response.json()
        if not data.get("ok"):
            raise SlackError(f"{method} failed: {data.get('error')}")
        return data

    async def post_message(
        self,
        channel: str,
        text: str,
        blocks: list[dict[str, Any]] | None = None,
        thread_ts: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        payload: dict[str, Any] = {"channel": channel, "text": text, "unfurl_links": False}
        if blocks:
            payload["blocks"] = blocks
        if thread_ts:
            payload["thread_ts"] = thread_ts
        if metadata:
            payload["metadata"] = metadata
        data = await self._call("chat.postMessage", payload)
        return str(data.get("ts", ""))

    async def update_message(
        self,
        channel: str,
        ts: str,
        text: str,
        blocks: list[dict[str, Any]],
        metadata: dict[str, Any] | None = None,
    ) -> None:
        payload: dict[str, Any] = {"channel": channel, "ts": ts, "text": text, "blocks": blocks}
        if metadata:
            payload["metadata"] = metadata
        await self._call("chat.update", payload)

    async def thread_parent(self, channel: str, thread_ts: str) -> dict[str, Any] | None:
        data = await self._call(
            "conversations.replies",
            {"channel": channel, "ts": thread_ts, "limit": 1, "include_all_metadata": "true"},
            use_get=True,
        )
        messages = data.get("messages", [])
        return messages[0] if messages else None

    async def get_message(self, channel: str, ts: str) -> dict[str, Any] | None:
        data = await self._call(
            "conversations.history",
            {"channel": channel, "latest": ts, "oldest": ts, "inclusive": "true", "limit": 1},
            use_get=True,
        )
        messages = data.get("messages", [])
        return messages[0] if messages else None

    async def user_info(self, user_id: str) -> dict[str, Any]:
        data = await self._call("users.info", {"user": user_id}, use_get=True)
        return data.get("user", {})
