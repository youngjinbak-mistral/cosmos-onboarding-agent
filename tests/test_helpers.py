import datetime

from worker.activities import _resolve_user, _title_name, tomorrow_kst
from worker.notion_api import OnsiteStint, parse_stint


def test_tomorrow_kst_crosses_date_line() -> None:
    now = datetime.datetime(2026, 12, 6, 16, 0, tzinfo=datetime.timezone.utc)
    assert tomorrow_kst(now) == "2026-12-08"
    now = datetime.datetime(2026, 12, 6, 9, 0, tzinfo=datetime.timezone.utc)
    assert tomorrow_kst(now) == "2026-12-07"


def test_title_name() -> None:
    assert _title_name("Haijin on site") == "Haijin"
    assert _title_name("Chloe on site (2)") == "Chloe"
    assert _title_name("Yong Wen on-site") == "Yong Wen"


def test_parse_stint() -> None:
    page = {
        "id": "p1",
        "properties": {
            "Name": {"type": "title", "title": [{"plain_text": "Haijin on site"}]},
            "Date": {"type": "date", "date": {"start": "2026-12-07", "end": "2027-04-30"}},
            "Team": {"type": "select", "select": {"name": "DS"}},
            "Assign": {"type": "people", "people": [{"person": {"email": "a@mistral.ai"}}, {"name": "x"}]},
        },
    }
    stint = parse_stint(page)
    assert stint == OnsiteStint("p1", "Haijin on site", "DS", "2026-12-07", "2027-04-30", ["a@mistral.ai"])
    assert parse_stint({"properties": {"Date": {"date": None}}}) is None


class FakeSlack:
    def __init__(self, by_email: dict[str, str]) -> None:
        self.by_email = by_email

    async def lookup_by_email(self, email: str) -> str | None:
        return self.by_email.get(email)


MEMBERS = [
    {"id": "U1", "real_name": "Hai Jin Shin", "profile": {"display_name": "Haijin"}},
    {"id": "U2", "real_name": "Yong Wen Chua", "profile": {"display_name": "yongwen"}},
    {"id": "U3", "real_name": "Chloé Daems", "profile": {"display_name": ""}},
]


async def test_resolve_prefers_email() -> None:
    stint = OnsiteStint("p", "Somebody on site", None, "2026-12-07", None, ["a@mistral.ai"])
    assert await _resolve_user(FakeSlack({"a@mistral.ai": "U9"}), stint, MEMBERS) == "U9"


async def test_resolve_falls_back_to_unique_name() -> None:
    slack = FakeSlack({})
    assert await _resolve_user(slack, OnsiteStint("p", "Haijin on site", None, "d", None, []), MEMBERS) == "U1"
    assert await _resolve_user(slack, OnsiteStint("p", "Yong Wen on site", None, "d", None, []), MEMBERS) == "U2"
    assert await _resolve_user(slack, OnsiteStint("p", "Kickoff", None, "d", None, []), MEMBERS) is None


async def test_resolve_handles_accents_and_ambiguity() -> None:
    slack = FakeSlack({})
    assert await _resolve_user(slack, OnsiteStint("p", "Chloe on site (2)", None, "d", None, []), MEMBERS) == "U3"
    twins = MEMBERS + [{"id": "U4", "real_name": "Haijin Kim", "profile": {}}]
    assert await _resolve_user(slack, OnsiteStint("p", "Haijin on site", None, "d", None, []), twins) is None
