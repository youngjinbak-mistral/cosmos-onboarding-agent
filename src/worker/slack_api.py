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
        self, channel: str, text: str, blocks: list[dict[str, Any]] | None = None, thread_ts: str | None = None
    ) -> str:
        payload: dict[str, Any] = {"channel": channel, "text": text, "unfurl_links": False}
        if blocks:
            payload["blocks"] = blocks
        if thread_ts:
            payload["thread_ts"] = thread_ts
        data = await self._call("chat.postMessage", payload)
        return str(data.get("ts", ""))

    async def user_info(self, user_id: str) -> dict[str, Any]:
        data = await self._call("users.info", {"user": user_id}, use_get=True)
        return data.get("user", {})

    async def lookup_by_email(self, email: str) -> str | None:
        try:
            data = await self._call("users.lookupByEmail", {"email": email}, use_get=True)
        except SlackError:
            return None
        return data.get("user", {}).get("id")

    async def channel_members(self, channel: str) -> list[str]:
        members: list[str] = []
        cursor = ""
        while True:
            params: dict[str, Any] = {"channel": channel, "limit": 200}
            if cursor:
                params["cursor"] = cursor
            data = await self._call("conversations.members", params, use_get=True)
            members.extend(data.get("members", []))
            cursor = data.get("response_metadata", {}).get("next_cursor", "")
            if not cursor:
                return members
