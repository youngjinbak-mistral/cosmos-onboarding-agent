import os
from dataclasses import dataclass


def _flag(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    slack_bot_token: str
    channel_id: str
    owner_user_id: str
    dry_run: bool
    dry_run_user_id: str
    qa_model: str


def load_settings() -> Settings:
    owner = os.environ.get("COSMOS_OWNER_USER_ID", "U0CC1A4LUPP")
    return Settings(
        slack_bot_token=os.environ.get("COSMOS_SLACK_BOT_TOKEN", ""),
        channel_id=os.environ.get("COSMOS_CHANNEL_ID", "C0CM77F4HPT"),
        owner_user_id=owner,
        dry_run=_flag("COSMOS_DRY_RUN", False),
        dry_run_user_id=os.environ.get("COSMOS_DRY_RUN_USER_ID", owner),
        qa_model=os.environ.get("COSMOS_QA_MODEL", "mistral-medium-latest"),
    )
