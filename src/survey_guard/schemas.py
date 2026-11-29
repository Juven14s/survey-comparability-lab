from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class Verdict(str, Enum):
    identical = "identical"
    different = "different"
    indeterminate = "indeterminate"


class Dimension(str, Enum):
    concept = "concept"
    population = "population"
    reference_period = "reference_period"
    scale_direction = "scale_direction"
    response_count = "response_count"


class ResponseOption(BaseModel):
    code: str
    label: str


class Question(BaseModel):
    id: str
    pillar: str = "Green"
    concept: str
    label: str
    survey_programme: str
    year: str
    item_name_source: str | None = None
    text: str
    responses_raw: str
    responses: list[ResponseOption] = Field(default_factory=list)
    source_url: str


class Evidence(BaseModel):
    side: Literal["a", "b", "both", "none"]
    quote: str


class DimensionAssessment(BaseModel):
    dimension: Dimension
    verdict: Verdict
    explanation: str
    evidence: list[Evidence] = Field(default_factory=list)
    provenance: Literal["rule", "llm", "gold"]


class Pair(BaseModel):
    id: str
    label: str
    split: Literal["development", "test"]
    question_a: Question
    question_b: Question
    gold: list[DimensionAssessment]

    @model_validator(mode="after")
    def has_all_dimensions(self) -> "Pair":
        seen = {item.dimension for item in self.gold}
        expected = set(Dimension)
        if seen != expected:
            raise ValueError(f"gold dimensions mismatch: {seen ^ expected}")
        return self


class ComparisonRequest(BaseModel):
    question_a: Question
    question_b: Question
    method: Literal["rules", "llm", "hybrid"] = "hybrid"


class ComparisonResponse(BaseModel):
    method: Literal["rules", "llm", "hybrid"]
    assessments: list[DimensionAssessment]
    warnings: list[str] = Field(default_factory=list)
    latency_ms: float


class ReviewDecision(str, Enum):
    confirm = "confirm"
    reject = "reject"
    unsure = "unsure"


class ReviewItem(BaseModel):
    dimension: Dimension
    model_verdict: Verdict
    decision: ReviewDecision
    corrected_verdict: Verdict | None = None
    note: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def correction_required_when_rejected(self) -> "ReviewItem":
        if self.decision == ReviewDecision.reject and self.corrected_verdict is None:
            raise ValueError("corrected_verdict is required when rejecting a verdict")
        return self


class ReviewSubmission(BaseModel):
    pair_id: str = Field(min_length=1, max_length=80)
    method: Literal["rules", "llm", "hybrid", "gold"]
    items: list[ReviewItem] = Field(min_length=1, max_length=5)
    reviewer_note: str = Field(default="", max_length=1000)


class ReviewReceipt(BaseModel):
    review_id: str
    stored_at: str


