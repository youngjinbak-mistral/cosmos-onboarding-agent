# Cosmos Onsite Buddy

Slack bot for `#onsite-cosmos`, the Cosmos (KakaoBank) on-site channel. It runs as Mistral Workflows on a managed deployment.

| Workflow | Started by | Does |
| --- | --- | --- |
| `cosmos-onsite-slack-events` | Slack trigger (`member_joined_channel`, `app_mention`) | Posts a welcome in the channel and DMs the on-site checklist to new members; answers @mentions in a thread from the knowledge pack |
| `cosmos-onsite-slack-events` (unknown questions) | Slack trigger (`app_mention`, `message.im`) | When the knowledge pack doesn't answer an on-topic question, replies in the thread that YJ was asked and DMs YJ the question. When YJ replies in that DM thread, posts the answer in the original thread and commits it to the knowledge pack on GitHub. Replying `skip` drops the question. |
| `cosmos-onsite-arrival-reminder` | Slack trigger (`block_actions` from the date picker in the welcome DM) | Confirms the first on-site day the person picked, waits durably until 18:00 KST the day before, then DMs the day-1 reminder. Picking a new date supersedes the old reminder. |

Answers come only from `src/worker/knowledge/cosmos_onsite.md`, curated from the KakaoBank Notion page, `#ops-cosmos` decisions, the Expenses & Travel policy and the IT travelling-abroad policy. 

## Editing what the bot knows

The source of truth is `src/worker/knowledge/cosmos_onsite.md` on the `main` branch. With `COSMOS_GITHUB_TOKEN` set, the bot reads it from GitHub on every question (cached for 60 seconds), so a commit to `main` takes effect within a minute, without redeploying. Without the token it uses the copy built into the deployed image, and changes need a redeploy.

- Edit the file on GitHub (pencil icon) and commit to `main`. Keep the `## [S<n>] Title` headings: the bot cites them as sources. Add a topic as a new `## [S<n>] Title` section.
- Answers YJ gives from Slack are appended to the `Answers from YJ (added from Slack)` section. Move or reword them freely.

The welcome checklist DM and the day-before reminder are written in `src/worker/messages.py`.

## Dry run

The bot is live by default. Set `COSMOS_DRY_RUN=true` (for example through a workspace secret bound to that variable) to send every message to `COSMOS_DRY_RUN_USER_ID` (default: the owner) as a DM marked `[DRY RUN]`, showing where it would have gone.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `COSMOS_SLACK_BOT_TOKEN` | none (workspace secret) | Bot token of the Cosmos Onsite Buddy Slack app |
| `COSMOS_CHANNEL_ID` | `C0CM77F4HPT` | `#onsite-cosmos` |
| `COSMOS_OWNER_USER_ID` | `U0CC1A4LUPP` | Youngjin Bak, program lead |
| `COSMOS_DRY_RUN` | `false` | Redirect all messages to the dry-run user |
| `COSMOS_DRY_RUN_USER_ID` | owner | Receives dry-run messages |
| `COSMOS_QA_MODEL` | `mistral-medium-latest` | Model for answers |
| `COSMOS_GITHUB_TOKEN` | none (workspace secret `cosmos_github_token`) | Fine-grained GitHub token for this repository only, Contents read and write: reads the knowledge pack live and commits answers from Slack |
| `COSMOS_KNOWLEDGE_BRANCH` | `main` | Branch the knowledge pack is read from and committed to |

## Slack app

Create the app from `deploy/slack-app-manifest.yaml`. Scopes: `app_mentions:read`, `chat:write`, `channels:read`, `groups:read`, `im:history`, `users:read`. Once the Studio Slack webhook exists, set its ingest URL as both the Event Subscriptions request URL (bot events `app_mention`, `member_joined_channel`, `message.im`) and the Interactivity request URL. In App Home, enable the Messages tab and allow users to send messages, so YJ can reply in the bot's DM threads. Invite the bot to `#onsite-cosmos`.

## Development

```bash
uv sync
uv run pytest
MISTRAL_API_KEY=... uv run python evals/run_local.py
```

`evals/qa_cases.jsonl` holds the Q&A test set, including traps (invented limits, client contact details, personal data in a channel, security workarounds, off-topic).

## Deployment

Managed deployment built from `deploy/docker/Dockerfile.worker`; the worker entrypoint is `python -m worker.entrypoints.worker`.
