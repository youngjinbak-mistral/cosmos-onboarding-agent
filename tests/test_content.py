import json

from worker import knowledge_store, messages, qa

PACK = knowledge_store.bundled_knowledge()

OWNER = "U0CC1A4LUPP"


def _all_text(blocks: list[dict]) -> str:
    return json.dumps(blocks)


def test_checklist_covers_required_onboarding_steps() -> None:
    text, blocks = messages.onboarding_checklist("U123", OWNER)
    body = _all_text(blocks)
    for needle in [
        "Navan",
        "Travelling Abroad Request Form",
        "Regular KKB ID",
        "name.ext.mstr",
        "at least 1 day before",
        "KakaoTalk",
        "+82-10-6231-0123",
        "KKB ID request sheet",
        "reservation@gravityhotel.com",
        "KRW 44,000",
        "Granola",
        "Daily update canvas",
        "room B6",
        "U0A9JFY83D0",
        "service desk",
        "sealed",
        "HDMI hub",
        "Alpha Dom Tower 6F",
        "Gravity Pangyo",
        "Task management",
        "first on-site day",
        "datepicker",
    ]:
        assert needle in body, needle
    assert f"<@{OWNER}>" in body
    assert "<@U123>" in text


def test_messages_never_contain_client_contacts() -> None:
    _, checklist = messages.onboarding_checklist("U123", OWNER)
    _, reminder = messages.arrival_reminder("U123", "2026-12-07", OWNER)
    for payload in (_all_text(checklist), _all_text(reminder), messages.channel_welcome("U123")):
        assert "kakaobank.com" not in payload
        assert "meliodi" not in payload


def test_knowledge_pack_has_no_client_emails() -> None:
    pack = PACK
    assert "@kakaobank.com" not in pack
    assert "@p.kakaobank.com" not in pack


def test_reminder_mentions_date() -> None:
    assert "tomorrow (2026-12-07)" in messages.arrival_reminder("U1", "2026-12-07", OWNER)[0]
    assert "today (2026-12-07)" in messages.arrival_reminder("U1", "2026-12-07", OWNER, is_today=True)[0]


def test_clean_question_strips_mentions() -> None:
    assert qa.clean_question("<@U0BOT> where is the office?") == "where is the office?"
    assert qa.clean_question("<@U0BOT|buddy>   ") == ""


def test_parse_answer_json_and_sources_rendered_as_titles() -> None:
    raw = json.dumps({"answer": "Go to the service desk [S5].", "sources": ["S5"], "covered": True})
    answer = qa.parse_answer(raw, OWNER)
    reply = qa.format_reply(answer, PACK)
    assert "[S5]" not in reply
    assert "Bringing your Mistral laptop into the office (registration)" in reply


def test_parse_answer_code_fence_and_unknown_source() -> None:
    raw = "```json\n" + json.dumps({"answer": "Ask @YJ.", "sources": ["S99"], "covered": False}) + "\n```"
    answer = qa.parse_answer(raw, OWNER)
    assert answer.covered is False
    assert f"<@{OWNER}>" in answer.answer
    assert "Source:" not in qa.format_reply(answer, PACK)


def test_parse_answer_empty_falls_back_to_owner() -> None:
    answer = qa.parse_answer("", OWNER)
    assert answer.covered is False
    assert OWNER in answer.answer


def test_system_prompt_embeds_pack() -> None:
    prompt = qa.system_prompt(PACK)
    assert "{knowledge}" not in prompt
    assert "## [S4] Two laptops" in prompt


def test_parse_answer_links_yj_to_owner() -> None:
    raw = json.dumps({"answer": "DM YJ with your details, or ask @YJ.", "sources": [], "covered": True})
    assert qa.parse_answer(raw, OWNER).answer == f"DM <@{OWNER}> with your details, or ask <@{OWNER}>."


def test_format_reply_splits_inline_bullets() -> None:
    answer = qa.QaAnswer(answer="• Use KakaoTalk or email. • Nothing else.", sources=[])
    assert qa.format_reply(answer, PACK) == "• Use KakaoTalk or email.\n• Nothing else."


def test_parse_answer_links_stan_but_not_full_name() -> None:
    raw = json.dumps({"answer": "Ask Stan or @Stan. Stan (Stanislas Pesic) helps.", "sources": [], "covered": True})
    text = qa.parse_answer(raw, OWNER).answer
    assert text == "Ask <@U0A9JFY83D0> or <@U0A9JFY83D0>. Stan (Stanislas Pesic) helps."


def test_parking_is_in_the_pack() -> None:
    assert "https://naver.me/FZ277oQY" in PACK
    assert "free parking" in PACK


def test_needs_owner_only_for_unknown_on_topic() -> None:
    assert qa.QaAnswer(answer="x", covered=False).needs_owner is True
    assert qa.QaAnswer(answer="x", covered=False, off_topic=True).needs_owner is False
    assert qa.QaAnswer(answer="x", covered=True).needs_owner is False


def test_format_reply_empty_answer_has_no_source_line() -> None:
    assert qa.format_reply(qa.QaAnswer(answer="", sources=["S5"], covered=False), PACK) == ""


def test_unknown_reply_with_and_without_hint() -> None:
    assert messages.unknown_question_reply("U1", OWNER).startswith("<@U1> I don't have the answer")
    with_hint = messages.unknown_question_reply("U1", OWNER, "Ask #ask-navan.")
    assert with_hint.startswith("<@U1> Ask #ask-navan.") and f"asked <@{OWNER}>" in with_hint
