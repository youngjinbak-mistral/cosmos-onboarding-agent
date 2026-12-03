from typing import Any

NOTION_KAKAOBANK = "https://app.notion.com/p/mistralai/KakaoBank-33e6ba59a7fe81d393f4d239593d70e6"
NOTION_TASKS = "https://app.notion.com/p/mistralai/Task-management-4226ba59a7fe80009109c44416a373b6"
DECK_STRATEGY = "https://docs.google.com/presentation/d/1bw6O9HyKDfumYclk2ghlzfC7xl16viJGdUWx_QzuoIY/edit"
DECK_KICKOFF = "https://docs.google.com/presentation/d/19-I5aza6qJBPw6RlUPDZCG1UKaJQ0j8XEcETPzOpLDM/edit"
EXPENSE_POLICY = "https://app.notion.com/p/18f6ba59a7fe81c1a120c0c860a157fe"
IT_TRAVEL = "https://app.notion.com/p/28d6ba59a7fe802195a0ea10fc49bad0"
KAKAOTALK_PC = "https://www.kakaocorp.com/page/service/all"
SITE_MAP = "https://place.map.kakao.com/672363218"
HOTEL_MAP = "https://kko.to/eVP3zDt2Uk"


def _section(text: str) -> dict[str, Any]:
    return {"type": "section", "text": {"type": "mrkdwn", "text": text}}


def channel_welcome(user_id: str) -> str:
    return (
        f"Welcome to #onsite-cosmos, <@{user_id}> :wave: I just sent you a DM with your on-site checklist. "
        "Mention me here with any on-site question (badge, laptops, KakaoTalk, hotel, expenses)."
    )


ARRIVAL_ACTION_ID = "cosmos_arrival_date"
ARRIVAL_BLOCK_PREFIX = "cosmos_arrival:"


def arrival_block(user_id: str, arrival: str | None = None, note: str | None = None) -> dict[str, Any]:
    if arrival:
        text = f"*6. Your first on-site day:* {arrival} :white_check_mark:\n{note or ''}".rstrip()
    else:
        text = "*6. When is your first on-site day?* Pick the date and I'll DM you a reminder the evening before (18:00 KST)."
    picker: dict[str, Any] = {
        "type": "datepicker",
        "action_id": ARRIVAL_ACTION_ID,
        "placeholder": {"type": "plain_text", "text": "First on-site day"},
    }
    if arrival:
        picker["initial_date"] = arrival
    return {
        "type": "section",
        "block_id": f"{ARRIVAL_BLOCK_PREFIX}{user_id}",
        "text": {"type": "mrkdwn", "text": text},
        "accessory": picker,
    }


def arrival_from_blocks(blocks: list[dict[str, Any]], user_id: str) -> str | None:
    for block in blocks:
        if block.get("block_id") == f"{ARRIVAL_BLOCK_PREFIX}{user_id}":
            return (block.get("accessory") or {}).get("initial_date")
    return None


def replace_arrival_block(blocks: list[dict[str, Any]], new_block: dict[str, Any]) -> list[dict[str, Any]]:
    return [new_block if b.get("block_id") == new_block["block_id"] else b for b in blocks]


def onboarding_checklist(user_id: str, owner_id: str) -> tuple[str, list[dict[str, Any]]]:
    text = f"Hi <@{user_id}>, here is your Cosmos (KakaoBank) on-site checklist."
    blocks = [
        _section(
            f"Hi <@{user_id}> :wave: Welcome to *Cosmos*, our KakaoBank (KKB) program. "
            f"Here is what to do before and on your first day on-site. Questions: mention me in #onsite-cosmos or ask <@{owner_id}>."
        ),
        {"type": "divider"},
        _section(
            "*1. Before you travel*\n"
            "• Agree your on-site dates with your manager, then book through *Navan* (ideally 3 weeks ahead). "
            f"Long stays must stay within Navan limits, and the policy has no Korea rate: check with your manager and #ask-navan. <{EXPENSE_POLICY}|Expenses & Travel policy>\n"
            f"• Fill the *IT - Travelling Abroad Request Form* and take travel insurance (Mistral pays for business trips). <{IT_TRAVEL}|IT - Travelling from abroad>\n"
            "• Keep Tailscale on (gw-0) and use a privacy screen."
        ),
        _section(
            "*2. KKB access (at least 1 day before)*\n"
            "• Staying more than 1 week and more than 3 days a week? Ask for a *Regular KKB ID* (badge + KKB laptop + seat). Otherwise you get a temporary pass each visit.\n"
            f"• For a Regular ID, *DM <@{owner_id}>* (not in a channel): your ID (`name.ext.mstr`, keep it short), mobile number and email.\n"
            f"• Bringing your Mistral laptop? Tell <@{owner_id}> at least 1 day ahead so KKB can register it."
        ),
        _section(
            "*3. KakaoTalk (mandatory)*\n"
            f"• Install KakaoTalk on your phone and Mistral laptop (<{KAKAOTALK_PC}|PC version>), and create an account.\n"
            "• Add YJ on KakaoTalk (ID `meliodi`) and send \"hi\" to be added to the chats.\n"
            "• KakaoTalk and email are the only bridge between your Mistral laptop and the KKB laptop."
        ),
        _section(
            "*4. Day 1 on-site*\n"
            f"• KKB office: Alpha Dom Tower 6F, 152 Pangyoyeok-ro (right at Pangyo Station). <{SITE_MAP}|Kakao Map>\n"
            f"• Team hotel: Gravity Pangyo. <{HOTEL_MAP}|Kakao Map>\n"
            "• Go to the *service desk*: your Mistral laptop gets *sealed* for the visit. Other gadgets (iPad...) need pre-registration.\n"
            "• Ask for your *access badge*, your *KKB laptop* (it never leaves the office) and an *HDMI hub* if needed.\n"
            "• Use Kakao Map or Naver Map and Kakao Taxi (Google Maps walking directions are limited in Korea)."
        ),
        _section(
            "*5. Reading list*\n"
            f"• <{DECK_STRATEGY}|KakaoBank - strategy & the role of AI (internal deck)>\n"
            f"• <{DECK_KICKOFF}|Program kickoff deck (11/24)>\n"
            f"• <{NOTION_KAKAOBANK}|KakaoBank program page> (read \"Practical Information\")\n"
            f"• <{NOTION_TASKS}|Task management>: check and confirm your tasks and schedule"
        ),
        arrival_block(user_id),
    ]
    return text, blocks


def arrival_reminder(user_id: str, arrival: str, owner_id: str, is_today: bool = False) -> tuple[str, list[dict[str, Any]]]:
    when = "today" if is_today else "tomorrow"
    text = f"Reminder: your first Cosmos on-site day is {when} ({arrival})."
    blocks = [
        _section(f"Hi <@{user_id}> :airplane: Your first Cosmos on-site day is *{when}* ({arrival}). Quick check for day 1:"),
        _section(
            f"• Mistral laptop registered with KKB? If you have not told <@{owner_id}> yet, do it *today*.\n"
            "• Service desk first: get your Mistral laptop sealed.\n"
            "• Ask for your access badge, KKB laptop and an HDMI hub if needed.\n"
            "• KakaoTalk installed and YJ (`meliodi`) added.\n"
            "• Address: Alpha Dom Tower 6F, 152 Pangyoyeok-ro, Pangyo Station. Daily sync around 10:30 KST.\n"
            "• Keep receipts for Navan."
        ),
    ]
    return text, blocks


def arrival_note(remind_on: str | None, status: str) -> str:
    if status == "scheduled":
        return f"I'll remind you on {remind_on} at 18:00 KST. You can change the date here anytime."
    if status == "immediate":
        return "That's very soon, so I've just sent you the day-1 reminder. You can change the date here anytime."
    return "That date has already passed. Pick your next on-site day if you have one."


def dry_run_wrapper(target: str, text: str) -> str:
    return f":test_tube: *[DRY RUN]* would send to {target}:\n{text}"
