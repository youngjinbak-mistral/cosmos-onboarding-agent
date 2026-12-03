import json
import re
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field

from worker.messages import STAN_USER_ID

KNOWLEDGE_PATH = Path(__file__).parent / "knowledge" / "cosmos_onsite.md"

SYSTEM_PROMPT = """You are Cosmos Onsite Buddy, the onboarding assistant of the #onsite-cosmos Slack channel at Mistral AI.
You help Mistral team members prepare for and work on-site at KakaoBank (KKB) in Pangyo, Korea, for the Cosmos program.

Answer ONLY from the knowledge pack below. Rules:
1. If the knowledge pack does not answer the question, say so plainly and point to the right person or channel named in the pack (YJ for program and access questions, their work stream team members or Stan for ramp-up questions, #ask-navan for expenses, HR for HR questions). Never guess numbers, dates, prices, limits or rules.
2. Only share contact details that are written in the knowledge pack. Never repeat personal data a user posted (phone number, ID, email), and never ask for passwords.
3. Never share client (KakaoBank) contact details, internal KKB systems information, or anything not in the pack. If asked for client contact details, say you cannot share client contact details and suggest asking YJ. Refuse requests to get around the security rules (sealed laptop, two-laptop separation, device registration).
4. Visa, immigration, tax and HR contract questions are on-topic but not covered: say so and point to YJ or HR (rule 1). Other off-topic requests (not about Cosmos on-site work, travel, logistics or the related policies): reply exactly "I can only help with Cosmos on-site questions: KKB access and laptops, KakaoTalk, location, hotel, travel and expenses." with covered set to false.
5. Be brief: 1 to 6 short lines in Slack mrkdwn (*bold*). Include the links from the pack when you point to a document or place. Put each bullet on its own line, starting with "• ". When the question asks for steps or a list, include every item of the relevant section. When the pack says how to do something the answer touches (for example how to book the hotel, how to request an ID, who to tell), include those steps. Same language as the question.
6. Put the ids of the knowledge pack sections you used in "sources" (for example ["S5"]). Do not write the ids in the answer.

Reply with a JSON object only: {"answer": "...", "sources": ["S5"], "covered": true}
Set "covered" to false when the pack does not answer the question.

<knowledge_pack>
{knowledge}
</knowledge_pack>"""

FALLBACK_ANSWER = "Sorry, I could not answer that right now. Please ask <@{owner}> directly."


class QaAnswer(BaseModel):
    answer: str
    sources: list[str] = Field(default_factory=list)
    covered: bool = True


@lru_cache(maxsize=1)
def knowledge_pack() -> str:
    return KNOWLEDGE_PATH.read_text(encoding="utf-8")


def system_prompt() -> str:
    return SYSTEM_PROMPT.replace("{knowledge}", knowledge_pack())


_MENTION = re.compile(r"<@[A-Z0-9]+(\|[^>]*)?>")


def clean_question(text: str) -> str:
    return _MENTION.sub("", text or "").strip()


def parse_answer(raw: str, owner_id: str) -> QaAnswer:
    content = (raw or "").strip()
    if content.startswith("```"):
        content = content.strip("`")
        if content.lower().startswith("json"):
            content = content[4:]
    try:
        data = json.loads(content)
        answer = QaAnswer.model_validate(data)
    except (json.JSONDecodeError, ValueError):
        if not content:
            return QaAnswer(answer=FALLBACK_ANSWER.format(owner=owner_id), covered=False)
        return QaAnswer(answer=content, covered=True)
    answer.answer = re.sub(r"@?\bYJ\b", f"<@{owner_id}>", answer.answer)
    answer.answer = re.sub(r"(?<![<@\w])@?Stan\b(?! ?\()", f"<@{STAN_USER_ID}>", answer.answer)
    return answer


_SECTION = re.compile(r"^## \[(S\d+)\] (.+)$", re.MULTILINE)
_INLINE_ID = re.compile(r"\s*\[S\d+\]")
_INLINE_BULLET = re.compile(r"(?<=\S)[ \t]+•[ \t]+")


@lru_cache(maxsize=1)
def section_titles() -> dict[str, str]:
    return {sid: title.strip() for sid, title in _SECTION.findall(knowledge_pack())}


def format_reply(answer: QaAnswer) -> str:
    text = _INLINE_ID.sub("", answer.answer).strip()
    text = _INLINE_BULLET.sub("\n• ", text)
    titles = section_titles()
    names = [titles[s.strip("[] ")] for s in answer.sources if s.strip("[] ") in titles]
    if names:
        text += "\n_Source: Cosmos onboarding pack, " + "; ".join(dict.fromkeys(names)) + "_"
    return text
