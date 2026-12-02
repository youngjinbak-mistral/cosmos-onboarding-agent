from dataclasses import dataclass
from typing import Any

import httpx

NOTION_API = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"


class NotionError(RuntimeError):
    pass


@dataclass(frozen=True)
class OnsiteStint:
    page_id: str
    title: str
    team: str | None
    start: str
    end: str | None
    assignee_emails: list[str]


def _title(properties: dict[str, Any]) -> str:
    for prop in properties.values():
        if prop.get("type") == "title":
            return "".join(part.get("plain_text", "") for part in prop.get("title", []))
    return ""


def parse_stint(page: dict[str, Any]) -> OnsiteStint | None:
    properties = page.get("properties", {})
    date = (properties.get("Date") or {}).get("date") or {}
    start = date.get("start")
    if not start:
        return None
    people = (properties.get("Assign") or {}).get("people") or []
    emails = [p.get("person", {}).get("email") for p in people]
    team = ((properties.get("Team") or {}).get("select") or {}).get("name")
    return OnsiteStint(
        page_id=page.get("id", ""),
        title=_title(properties),
        team=team,
        start=start[:10],
        end=(date.get("end") or None) and date["end"][:10],
        assignee_emails=[e for e in emails if e],
    )


class NotionClient:
    def __init__(self, token: str, http: httpx.AsyncClient | None = None) -> None:
        if not token:
            raise NotionError("COSMOS_NOTION_TOKEN is not set")
        self._token = token
        self._http = http

    async def stints_starting_on(self, database_id: str, day: str) -> list[OnsiteStint]:
        payload = {"filter": {"property": "Date", "date": {"equals": day}}, "page_size": 100}
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Notion-Version": NOTION_VERSION,
            "Content-Type": "application/json",
        }
        client = self._http or httpx.AsyncClient(timeout=30)
        try:
            response = await client.post(f"{NOTION_API}/databases/{database_id}/query", json=payload, headers=headers)
        finally:
            if self._http is None:
                await client.aclose()
        if response.status_code >= 400:
            raise NotionError(f"Notion query failed: {response.status_code} {response.text[:200]}")
        stints = [parse_stint(page) for page in response.json().get("results", [])]
        return [s for s in stints if s is not None and s.start == day]
