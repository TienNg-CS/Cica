"""AI Skincare Advisory module: OR-Tools CP-SAT routine solver + grounded RAG Q&A."""

from .service import (
    AiChatRequest,
    AiChatResponse,
    AiFeedbackRequest,
    AiFeedbackResponse,
    AiFeedbackSummaryResponse,
    AiMetaResponse,
    AiSolveRequest,
    AiSolveResponse,
    ai_meta,
    get_feedback_summary,
    get_ml_health,
    handle_chat,
    handle_solve,
    record_feedback,
    stream_chat_events,
)

__all__ = [
    "AiChatRequest",
    "AiChatResponse",
    "AiFeedbackRequest",
    "AiFeedbackResponse",
    "AiFeedbackSummaryResponse",
    "AiMetaResponse",
    "AiSolveRequest",
    "AiSolveResponse",
    "ai_meta",
    "get_feedback_summary",
    "get_ml_health",
    "handle_chat",
    "handle_solve",
    "record_feedback",
    "stream_chat_events",
]
