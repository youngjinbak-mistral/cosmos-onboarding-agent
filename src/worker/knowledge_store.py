import base64
import datetime
import re
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

BUNDLED_PATH = Path(__file__).parent / "knowledge" / "cosmos_onsite.md"
GITHUB_API = "https://api.github.com"
CACHE_SECONDS = 60
LEARNED_HEADING_TITLE = "Answers from YJ (added from Slack)"

_cache: dict[str, tuple[float, str]] = {}


class KnowledgeStoreError(RuntimeError):
    pass


@dataclass(frozen=True)
class KnowledgeSource:
    token: str
    repo: str
    path: str
    branch: str

    @property
    def enabled(self) -> bool:
        return bool(self.token)


def bundled_knowledge() -> str:
    return BUNDLED_PATH.read_text(encoding="utf-8")


def _headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


async def _get_file(source: KnowledgeSource, http: httpx.AsyncClient) -> tuple[str, str]:
    response = await http.get(
        f"{GITHUB_API}/repos/{source.repo}/contents/{source.path}",
        params={"ref": source.branch},
        headers=_headers(source.token),
    )
    if response.status_code >= 400:
        raise KnowledgeStoreError(f"GitHub read failed: {response.status_code}")
    data = response.json()
    content = base64.b64decode(data["content"]).decode("utf-8")
    return content, data["sha"]


async def load_knowledge(source: KnowledgeSource, http: httpx.AsyncClient | None = None) -> str:
    if not source.enabled:
        return bundled_knowledge()
    cached = _cache.get(source.branch)
    if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
        return cached[1]
    client = http or httpx.AsyncClient(timeout=20)
    try:
        content, _ = await _get_file(source, client)
    except (KnowledgeStoreError, httpx.HTTPError):
        return cached[1] if cached else bundled_knowledge()
    finally:
        if http is None:
            await client.aclose()
    _cache[source.branch] = (time.monotonic(), content)
    return content


_SECTION_ID = re.compile(r"^## \[S(\d+)\] (.+)$", re.MULTILINE)


def _one_line(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def add_learned_answer(content: str, question: str, answer: str, day: datetime.date) -> str:
    entry = f"- Q: {_one_line(question)}\n  A: {_one_line(answer)} (YJ, {day.isoformat()})\n"
    sections = _SECTION_ID.findall(content)
    learned = next((sid for sid, title in sections if title.strip() == LEARNED_HEADING_TITLE), None)
    text = content.rstrip("\n") + "\n"
    if learned is None:
        next_id = max((int(sid) for sid, _ in sections), default=0) + 1
        return text + f"\n## [S{next_id}] {LEARNED_HEADING_TITLE}\n" + entry
    start = text.index(f"## [S{learned}] {LEARNED_HEADING_TITLE}")
    following = _SECTION_ID.search(text, start + 1)
    if following is None:
        return text + entry
    insert_at = following.start()
    before = text[:insert_at].rstrip("\n") + "\n"
    return before + entry + "\n" + text[insert_at:]


async def commit_learned_answer(
    source: KnowledgeSource,
    question: str,
    answer: str,
    day: datetime.date,
    http: httpx.AsyncClient | None = None,
) -> str:
    if not source.enabled:
        raise KnowledgeStoreError("COSMOS_GITHUB_TOKEN is not set")
    client = http or httpx.AsyncClient(timeout=20)
    try:
        content, sha = await _get_file(source, client)
        updated = add_learned_answer(content, question, answer, day)
        response = await client.put(
            f"{GITHUB_API}/repos/{source.repo}/contents/{source.path}",
            headers=_headers(source.token),
            json={
                "message": f"Add answer from Slack: {_one_line(question)[:60]}",
                "content": base64.b64encode(updated.encode("utf-8")).decode("ascii"),
                "sha": sha,
                "branch": source.branch,
            },
        )
    finally:
        if http is None:
            await client.aclose()
    if response.status_code >= 400:
        raise KnowledgeStoreError(f"GitHub write failed: {response.status_code}")
    _cache[source.branch] = (time.monotonic(), updated)
    return str(response.json().get("commit", {}).get("html_url", ""))
