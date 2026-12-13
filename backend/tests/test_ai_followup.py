"""Follow-up questions inside one conversation use the earlier questions, answers and shown products.

Offline: no model is configured, so these exercise the deterministic carry-over in app/ai/followup.py.
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.ai import followup
from app.ai.knowledge import extract_profile_signals
from app.ai.service import AiChatRequest, ChatTurn, handle_chat
from app.db import Base
from app.repository import load_seed, upsert_products


@pytest.fixture(scope="module")
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as s:
        upsert_products(s, load_seed())
        yield s


def _talk(session, *messages: str):
    """Send ``messages`` one after another, carrying history the way the web client does."""
    history: list[ChatTurn] = []
    res = None
    for msg in messages:
        res = handle_chat(AiChatRequest(message=msg, history=history), session, lang="vi")
        history += [
            ChatTurn(role="user", text=msg),
            ChatTurn(role="assistant", text=res.reply, product_ids=[p.id for p in res.products][:10]),
        ]
    return res, history


# ------------------------------------------------------------------ detection


def test_short_questions_without_their_own_subject_are_follow_ups():
    history = [ChatTurn(role="user", text="Retinol là gì?"), ChatTurn(role="assistant", text="...")]
    assert followup.is_followup("Dùng buổi sáng được không?", history)
    assert followup.is_followup("Còn kem dưỡng thì sao?", history)
    assert followup.is_followup("Cái thứ 2 thì sao?", history)
    assert not followup.is_followup("Gợi ý serum vitamin C cho da dầu mụn", history)
    assert not followup.is_followup("Dùng buổi sáng được không?", [])


def test_skin_phrase_reads_the_owners_skin():
    assert followup.skin_phrase_of("Da mình khô và nhạy cảm") == "da khô nhạy cảm"
    assert followup.skin_phrase_of("Da mình dầu, hay bị mụn ẩn") == "da dầu"
    assert followup.skin_phrase_of("Retinol là gì?") == ""


def test_face_wash_for_dry_skin_is_not_combination_skin():
    # 'mặt' used to match the 'ma' of 'da hỗn hợp ... mà'.
    assert extract_profile_signals("sữa rửa mặt cho da khô").get("skin_type") != "combo_dry"


# ------------------------------------------------------------------ products


def test_price_follow_up_keeps_the_category(session):
    res, _ = _talk(session, "Gợi ý kem chống nắng cho da dầu", "Cái nào dưới 200k?")
    assert res.intent == "product_handoff" and res.products
    assert all(p.category == "sunscreen" for p in res.products)
    assert all(p.price_vnd <= 200_000 for p in res.products)


def test_new_category_keeps_the_skin_type(session):
    res, _ = _talk(session, "Gợi ý sữa rửa mặt cho da khô", "Còn kem dưỡng thì sao?")
    assert res.products and all(p.category == "moisturizer" for p in res.products)
    assert "Da khô" in res.reply


def test_ordinal_points_at_the_product_shown(session):
    first, history = _talk(session, "Gợi ý serum vitamin C")
    second_id = first.products[1].id
    res = handle_chat(AiChatRequest(message="Cái thứ 2 có hợp da nhạy cảm không?", history=history), session, lang="vi")
    assert [p.id for p in res.products] == [second_id]


def test_cheaper_follow_up_never_shows_pricier_products(session):
    first, history = _talk(session, "Gợi ý toner cho da dầu dưới 300k")
    cheapest = min(p.price_vnd for p in first.products)
    res = handle_chat(AiChatRequest(message="Rẻ hơn nữa được không?", history=history), session, lang="vi")
    assert res.products
    prices = [p.price_vnd for p in res.products]
    assert prices == sorted(prices)
    # Either everything is cheaper, or the reply says nothing fits and shows the cheapest there are.
    assert all(p < cheapest for p in prices) or "chưa có sản phẩm nào khớp" in res.reply


def test_skin_said_earlier_shapes_a_later_product_search(session):
    res, _ = _talk(session, "Da mình khô và nhạy cảm", "Gợi ý kem chống nắng")
    assert res.products and all(p.category == "sunscreen" for p in res.products)
    assert "Da khô" in res.reply


# ------------------------------------------------------------------ knowledge


def test_how_to_fix_follows_the_problem_asked_before(session):
    res, _ = _talk(session, "Tại sao bôi kem chống nắng bị vón cục?", "Khắc phục thế nào?")
    assert res.citations and res.citations[0].doc_id.startswith("KB-TRBL-01")


def test_ingredients_to_avoid_follow_the_problem_asked_before(session):
    res, _ = _talk(session, "Mụn nấm là gì?", "Nên tránh những thành phần nào?")
    assert any(c.doc_id.startswith(("KB-SCI-03", "KB-ACT-06")) for c in res.citations[:3])


def test_when_to_restart_an_active_follows_the_procedure_said_before(session):
    res, _ = _talk(session, "Mình vừa đi laser về", "Mấy ngày thì được dùng retinol lại?")
    assert any(c.doc_id.startswith("KB-RTN-03") for c in res.citations[:3])


@pytest.mark.parametrize("question", ["Dùng buổi sáng được không?", "Da nhạy cảm dùng được không?"])
def test_question_about_it_stays_on_the_active_asked_before(session, question):
    res, _ = _talk(session, "Retinol là gì?", question)
    assert res.citations and res.citations[0].doc_id.startswith(("KB-ACT-01", "ACT-01"))


# ------------------------------------------------------------------ fixes from the chat eval


@pytest.mark.parametrize(
    "text",
    [
        "bầu bí có dùng BHA được không ạ",
        "Nốt ruồi trên má to ra nhanh và hay chảy máu",
        "My mole is growing and itchy",
        "mình bị chàm ở má có dùng retinol dc ko",
    ],
)
def test_red_flags_stop(text):
    from app.ai.knowledge import detect_medical_stop

    assert detect_medical_stop(text)[0] is not None


@pytest.mark.parametrize(
    "text",
    [
        "đốm nâu trên má lan rộng ra",
        "nặn mụn bị chảy máu",
        "da mình bị chậm lành",
        "Bị châm chích thì sao?",
        "chấm mụn bằng gì",
        "không bị chàm đâu, chỉ khô thôi",
    ],
)
def test_ordinary_words_do_not_stop(text):
    from app.ai.knowledge import detect_medical_stop

    assert detect_medical_stop(text)[0] is None


def test_knowledge_question_after_products_starts_a_new_topic(session):
    res, _ = _talk(session, "Gợi ý sữa rửa mặt cho da khô", "Mụn nấm là gì?")
    assert not res.products and res.citations[0].doc_id.startswith("KB-SCI-03")


def test_bold_lines_of_a_document_answer_are_not_products(session):
    res, _ = _talk(session, "Vitamin C nên dùng sáng hay tối?", "Bị châm chích thì sao?")
    assert not res.products and res.intent != "product_handoff"


def test_english_follow_ups(session):
    res, _ = _talk(session, "Suggest a sunscreen for oily skin", "Any under 200k?")
    assert res.products and all(p.category == "sunscreen" and p.price_vnd <= 200_000 for p in res.products)
    res, _ = _talk(session, "What is niacinamide?", "Can I use it with vitamin C?")
    assert res.intent == "interaction_qa"


def test_comparing_two_kinds_is_a_question_not_a_search(session):
    res, _ = _talk(session, "kcn vat ly vs hoa hoc cai nao tot hon z")
    assert res.intent == "knowledge_qa" and res.citations[0].doc_id.startswith("KB-SCI-02")
