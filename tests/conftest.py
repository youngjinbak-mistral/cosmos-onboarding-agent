import pytest

from mistralai.workflows.testing.fixtures import (  # noqa: F401
    clear_dependency_cache,
    disable_otel_export,
    mock_upsert_search_attributes,
    setup_test_config,
    temporal_env,
    temporal_env_with_converter,
)

CHANNEL = "C0CM77F4HPT"
OWNER = "U0CC1A4LUPP"


@pytest.fixture(autouse=True)
def cosmos_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COSMOS_SLACK_BOT_TOKEN", "xoxb-test")
    monkeypatch.setenv("COSMOS_NOTION_TOKEN", "ntn-test")
    monkeypatch.setenv("COSMOS_CHANNEL_ID", CHANNEL)
    monkeypatch.setenv("COSMOS_OWNER_USER_ID", OWNER)
    monkeypatch.delenv("COSMOS_DRY_RUN", raising=False)
    monkeypatch.delenv("COSMOS_DRY_RUN_USER_ID", raising=False)
