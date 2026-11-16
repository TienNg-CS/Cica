from typing import Literal

from pydantic import BaseModel, Field

Concern = Literal["acne", "blackheads", "dark_spots", "dullness", "aging", "redness", "dehydration", "oiliness"]


class QuizAnswers(BaseModel):
    """Đáp án quiz (xem docs/quiz-spec.md)."""

    skin_type: Literal["oily", "dry", "combination", "normal", "unsure"]
    concerns: list[Concern] = Field(default_factory=list, max_length=3)
    sensitivity: Literal["low", "medium", "high"] = "low"
    avoid: list[Literal["fragrance", "alcohol", "essential_oils", "silicone", "other"]] = Field(default_factory=list)
    avoid_other: list[str] = Field(default_factory=list)
    experience: list[Literal["none", "acids", "retinoid", "vitamin_c"]] = Field(default_factory=list)
    budget: Literal["low", "mid", "high", "any"] = "any"
    routine_size: Literal["minimal", "standard", "full"] = "standard"
    makeup: Literal["none", "sunscreen_only", "makeup"] = "sunscreen_only"
    makeup_frequency: Literal["daily", "often", "sometimes"] | None = None  # chỉ hỏi khi makeup = "makeup"
    environment: Literal["outdoor", "indoor_ac", "mixed"] = "mixed"
    style: Literal["western", "korean", "no_preference"] = "no_preference"


class SkinProfile(BaseModel):
    skin_type: Literal["oily", "dry", "combination", "normal"]
    skin_type_inferred: bool = False
    concerns: list[str]
    sensitivity: Literal["low", "medium", "high"]
    sensitive_mode: bool
    avoid_tags: list[str]
    avoid_tokens: list[str]
    experienced: bool
    experience: list[str]
    budget: str
    routine_size: str
    oil_cleanser: Literal["none", "nightly", "on_makeup_days"]
    climate: Literal["humid", "dry", "mixed"]
    style: Literal["western", "korean", "neutral"]
