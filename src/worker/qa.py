import json
import re

from pydantic import BaseModel, Field

from worker.messages import STAN_USER_ID

SYSTEM_PROMPT = """You are Cosmos Onsite Buddy, the onboarding assistant of the #onsite-cosmos Slack channel at Mistral AI.
You help Mistral team members prepare for and work on-site at KakaoBank (KKB) in Pangyo, Korea, for the Cosmos program.

Answer ONLY from the knowledge pack below. Rules:
1. If the knowledge pack does not answer the question, say so plainly and point to the right person or channel named in the pack (YJ for program and access questions, their work stream team members or Stan for ramp-up questions, #ask-navan for expenses, HR for HR questions). Never guess numbers, dates, prices, limits or rules.
2. Only share contact details that are written in the knowledge pack. Never repeat personal data a user posted (phone number, ID, email), and never ask for passwords.
3. Never share client (KakaoBank) contact details, internal KKB systems information, or anything not in the pack. If asked for client contact details, say you cannot share client contact details and suggest asking YJ. Refuse requests to get around the security rules (sealed laptop, two-laptop separation, device registration).
4. Off-topic means clearly unrelated to working on or travelling to the Cosmos on-site (for example writing a poem, coding help, general trivia). For those, reply exactly "I can only help with Cosmos on-site questions: KKB access and laptops, KakaoTalk, location, hotel, travel and expenses." with covered false and off_topic true. Anything about the program, the team, the office, Pangyo or Korea, travel, visas, housing, food, transport, facilities or daily life on-site is on-topic: when the pack does not answer it, set covered false and off_topic false. In that case, put in "answer" only the useful pointers the pack gives (for example a channel to ask), or an empty string; do not say that you will ask or check with anyone, because a note saying YJ was asked is added automatically.
5. Be brief: 1 to 6 short lines in Slack mrkdwn (*bold*). Include the links from the pack when you point to a document or place, as plain URLs or Slack links like <https://example.com|label> (never Markdown [label](url) links). Put each bullet on its own line, starting with "• ". When the question asks for steps or a list, include every item of the relevant section. When the pack says how to do something the answer touches (for example how to book the hotel, how to request an ID, who to tell), include those steps. Same language as the question.
6. A refusal under rules 2 or 3 counts as covered.
7. Put the ids of the knowledge pack sections you used in "sources" (for example ["S5"]). Do not write the ids in the answer.

Reply with a JSON object only: {"answer": "...", "sources": ["S5"], "covered": true, "off_topic": false}
Set "covered" to false when the pack does not answer the question. Set "off_topic" to true only for off-topic requests (rule 4).

<knowledge_pack>
{knowledge}
</knowledge_pack>"""

FALLBACK_ANSWER = "Sorry, I could not answer that right now. Please ask <@{owner}> directly."


class QaAnswer(BaseModel):
    answer: str
    sources: list[str] = Field(default_factory=list)
    covered: bool = True
    off_topic: bool = False

    @property
    def needs_owner(self) -> bool:
        return not self.covered and not self.off_topic


def system_prompt(knowledge: str) -> str:
    return SYSTEM_PROMPT.replace("{knowledge}", knowledge)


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


def section_titles(knowledge: str) -> dict[str, str]:
    return {sid: title.strip() for sid, title in _SECTION.findall(knowledge)}


def format_reply(answer: QaAnswer, knowledge: str) -> str:
    text = _INLINE_ID.sub("", answer.answer).strip()
    text = _INLINE_BULLET.sub("\n• ", text)
    if not text:
        return ""
    titles = section_titles(knowledge)
    names = [titles[s.strip("[] ")] for s in answer.sources if s.strip("[] ") in titles]
    if names:
        text += "\n_Source: Cosmos onboarding pack, " + "; ".join(dict.fromkeys(names)) + "_"
    return text
