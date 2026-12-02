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
        _section(
            "*6. Reminder*\n"
            "I'll DM you the day before your on-site start date listed in the Cosmos *Team schedule* in Notion. "
            f"Not listed yet? Ask <@{owner_id}> to add you."
        ),
    ]
    return text, blocks


def arrival_reminder(user_id: str, start: str, end: str | None, owner_id: str) -> tuple[str, list[dict[str, Any]]]:
    period = f"{start} to {end}" if end else start
    text = f"Reminder: your Cosmos on-site stint starts tomorrow ({period})."
    blocks = [
        _section(
            f"Hi <@{user_id}> :airplane: Your Cosmos on-site stint starts *tomorrow* ({period}). Quick check for day 1:"
        ),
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


def owner_unresolved_stint(title: str, start: str) -> str:
    return (
        f"Arrival reminder skipped: I could not find the Slack user for \"{title}\" (starts {start}) in the Team schedule. "
        "Add the person in the Assign column, or remind them yourself."
    )


def dry_run_wrapper(target: str, text: str) -> str:
    return f":test_tube: *[DRY RUN]* would send to {target}:\n{text}"
