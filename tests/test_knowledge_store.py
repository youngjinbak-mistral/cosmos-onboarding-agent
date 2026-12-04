import base64
import datetime
import json

import httpx
import pytest
import respx

from worker import knowledge_store
from worker.knowledge_store import KnowledgeSource, add_learned_answer

DAY = datetime.date(2026, 12, 4)
SOURCE = KnowledgeSource(token="ghp-test", repo="o/r", path="k.md", branch="main")
URL = "https://api.github.com/repos/o/r/contents/k.md"
BASE = "# Pack\n\n## [S1] One\n- a\n\n## [S2] Two\n- b\n"


@pytest.fixture(autouse=True)
def clear_cache() -> None:
    knowledge_store._cache.clear()


def test_add_creates_learned_section_with_next_id() -> None:
    out = add_learned_answer(BASE, "Is there a gym?\n", "Yes,  on 3F.", DAY)
    assert out.endswith(
        "## [S3] Answers from YJ (added from Slack)\n- Q: Is there a gym?\n  A: Yes, on 3F. (YJ, 2026-12-04)\n"
    )


def test_add_appends_to_existing_section_even_if_not_last() -> None:
    once = add_learned_answer(BASE, "Q1", "A1", DAY)
    with_after = once + "\n## [S4] Later\n- c\n"
    out = add_learned_answer(with_after, "Q2", "A2", DAY)
    learned = out[out.index("## [S3]") : out.index("## [S4]")]
    assert "Q: Q1" in learned and "Q: Q2" in learned
    assert out.count("## [S3]") == 1
    assert out.rstrip().endswith("- c")


async def test_load_without_token_uses_bundled_file() -> None:
    text = await knowledge_store.load_knowledge(KnowledgeSource("", "o/r", "k.md", "main"))
    assert text == knowledge_store.bundled_knowledge()


def _file_response(content: str, sha: str = "abc") -> httpx.Response:
    return httpx.Response(200, json={"content": base64.b64encode(content.encode()).decode(), "sha": sha})


async def test_load_reads_github_and_falls_back_on_error() -> None:
    with respx.mock() as router:
        route = router.get(URL).mock(return_value=_file_response(BASE))
        assert await knowledge_store.load_knowledge(SOURCE) == BASE
        assert route.calls[0].request.url.params["ref"] == "main"
    knowledge_store._cache.clear()
    with respx.mock() as router:
        router.get(URL).mock(return_value=httpx.Response(500))
        assert await knowledge_store.load_knowledge(SOURCE) == knowledge_store.bundled_knowledge()


async def test_commit_puts_updated_file_with_sha() -> None:
    with respx.mock() as router:
        router.get(URL).mock(return_value=_file_response(BASE, sha="s1"))
        put = router.put(URL).mock(
            return_value=httpx.Response(200, json={"commit": {"html_url": "https://github.com/o/r/commit/1"}})
        )
        url = await knowledge_store.commit_learned_answer(SOURCE, "Gym?", "3F", DAY)
    assert url == "https://github.com/o/r/commit/1"
    body = json.loads(put.calls[0].request.content)
    assert body["sha"] == "s1" and body["branch"] == "main"
    assert "Q: Gym?" in base64.b64decode(body["content"]).decode()
    assert "Q: Gym?" in await knowledge_store.load_knowledge(SOURCE)


async def test_commit_without_token_fails() -> None:
    with pytest.raises(knowledge_store.KnowledgeStoreError):
        await knowledge_store.commit_learned_answer(KnowledgeSource("", "o/r", "k.md", "main"), "q", "a", DAY)
