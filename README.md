# Cosmos Onsite Buddy

Slack bot for `#onsite-cosmos`, the Cosmos (KakaoBank) on-site channel. It runs as Mistral Workflows on a managed deployment.

| Workflow | Started by | Does |
| --- | --- | --- |
| `cosmos-onsite-slack-events` | Slack trigger (`member_joined_channel`, `app_mention`) | Posts a welcome in the channel and DMs the on-site checklist to new members; answers @mentions in a thread from the knowledge pack |
| `cosmos-onsite-arrival-reminder` | Slack trigger (`block_actions` from the date picker in the welcome DM) | Confirms the first on-site day the person picked, waits durably until 18:00 KST the day before, then DMs the day-1 reminder. Picking a new date supersedes the old reminder. |

Answers come only from `src/worker/knowledge/cosmos_onsite.md`, curated from the KakaoBank Notion page, `#ops-cosmos` decisions, the Expenses & Travel policy and the IT travelling-abroad policy. Update that file to change what the bot knows.

## Dry run

`COSMOS_DRY_RUN` defaults to `true`: every message is sent to `COSMOS_DRY_RUN_USER_ID` (default: the owner) as a DM marked `[DRY RUN]`, showing where it would have gone. Set `COSMOS_DRY_RUN=false` to go live.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `COSMOS_SLACK_BOT_TOKEN` | none (workspace secret) | Bot token of the Cosmos Onsite Buddy Slack app |
| `COSMOS_CHANNEL_ID` | `C0CM77F4HPT` | `#onsite-cosmos` |
| `COSMOS_OWNER_USER_ID` | `U0CC1A4LUPP` | Youngjin Bak, program lead |
| `COSMOS_DRY_RUN` | `true` | Redirect all messages to the dry-run user |
| `COSMOS_DRY_RUN_USER_ID` | owner | Receives dry-run messages |
| `COSMOS_QA_MODEL` | `mistral-medium-latest` | Model for answers |

## Slack app

Create the app from `deploy/slack-app-manifest.yaml`. Scopes: `app_mentions:read`, `chat:write`, `channels:read`, `groups:read`, `im:history`, `users:read`. Once the Studio Slack webhook exists, set its ingest URL as both the Event Subscriptions request URL (bot events `app_mention`, `member_joined_channel`) and the Interactivity request URL. Invite the bot to `#onsite-cosmos`.

## Development

```bash
uv sync
uv run pytest
MISTRAL_API_KEY=... uv run python evals/run_local.py
```

`evals/qa_cases.jsonl` holds the Q&A test set, including traps (invented limits, client contact details, personal data in a channel, security workarounds, off-topic).

## Deployment

Managed deployment built from `deploy/docker/Dockerfile.worker`; the worker entrypoint is `python -m worker.entrypoints.worker`.
