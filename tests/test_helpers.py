import datetime

from worker import messages
from worker.activities import KST, plan_for, today_kst

UTC = datetime.timezone.utc


def test_today_kst_crosses_date_line() -> None:
    assert today_kst(datetime.datetime(2026, 12, 6, 16, 0, tzinfo=UTC)) == datetime.date(2026, 12, 7)
    assert today_kst(datetime.datetime(2026, 12, 6, 9, 0, tzinfo=UTC)) == datetime.date(2026, 12, 6)


def test_plan_schedules_day_before_at_18_kst() -> None:
    now = datetime.datetime(2026, 12, 2, 3, 0, tzinfo=UTC)
    status, remind_at = plan_for(datetime.date(2026, 12, 7), now)
    assert status == "scheduled"
    assert remind_at == datetime.datetime(2026, 12, 6, 18, 0, tzinfo=KST)


def test_plan_immediate_when_reminder_time_passed() -> None:
    now = datetime.datetime(2026, 12, 6, 10, 0, tzinfo=UTC)
    assert plan_for(datetime.date(2026, 12, 7), now)[0] == "immediate"
    assert plan_for(datetime.date(2026, 12, 6), now)[0] == "immediate"


def test_plan_rejects_past_and_far_dates() -> None:
    now = datetime.datetime(2026, 12, 2, 3, 0, tzinfo=UTC)
    assert plan_for(datetime.date(2026, 12, 1), now) == ("past", None)
    assert plan_for(datetime.date(2027, 6, 1), now) == ("too_far", None)


def test_arrival_block_roundtrip() -> None:
    _, blocks = messages.onboarding_checklist("U1", "U0")
    assert messages.arrival_from_blocks(blocks, "U1") is None
    updated = messages.replace_arrival_block(blocks, messages.arrival_block("U1", "2026-12-07", "note"))
    assert len(updated) == len(blocks)
    assert messages.arrival_from_blocks(updated, "U1") == "2026-12-07"
    assert messages.arrival_from_blocks(updated, "U2") is None


def test_live_by_default(monkeypatch) -> None:
    from worker.config import load_settings

    monkeypatch.delenv("COSMOS_DRY_RUN", raising=False)
    assert load_settings().dry_run is False
    monkeypatch.setenv("COSMOS_DRY_RUN", "true")
    assert load_settings().dry_run is True
