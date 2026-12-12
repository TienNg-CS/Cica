from app.ai.rag_store import get_rag_store, load_section_questions


def test_every_question_group_points_at_exactly_one_section():
    """Renaming a '## ' heading in kb_docs silently drops its questions; this catches that."""
    chunks = get_rag_store().chunks
    broken = [
        (doc_id, heading_part)
        for doc_id, sections in load_section_questions().items()
        for heading_part in sections
        if sum(c.base_doc_id == doc_id and heading_part.lower() in c.section.lower() for c in chunks) != 1
    ]
    assert broken == []


def test_vietnamese_question_without_question_mark_is_answered_from_documents():
    result = get_rag_store().search("bao lâu phải bôi lại kem chống nắng", top_k=3, use_dense=False)
    assert result["hits"][0]["base_doc_id"] in ("KB-RTN-01", "KB-SCI-02")
