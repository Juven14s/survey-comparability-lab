from __future__ import annotations

import re

from .schemas import Dimension, DimensionAssessment, Question, Verdict


TEMPORAL_RE = re.compile(
    r"\b(?:today|now|currently|at present|last|past|previous|during|before|after|"
    r"daily|weekly|monthly|year|years|month|months|week|weeks|day|days|future|"
    r"if you were to|at this moment)\b",
    re.IGNORECASE,
)
POPULATION_RE = re.compile(
    r"\b(?:world|country|people|population|public|citizens|households?|children|"
    r"adults?|workers?|employees?|neighbou?rhood|community|area where you live|"
    r"many people)\b",
    re.IGNORECASE,
)


def _material(question: Question) -> str:
    return f"{question.text}\n{question.responses_raw}"


def _has_explicit(pattern: re.Pattern[str], question: Question) -> bool:
    return bool(pattern.search(_material(question)))


def apply_semantic_guardrails(
    assessments: list[DimensionAssessment], a: Question, b: Question
) -> tuple[list[DimensionAssessment], list[str]]:
    """Downgrade unsupported semantic differences instead of inventing context."""

    guarded: list[DimensionAssessment] = []
    warnings: list[str] = []
    for assessment in assessments:
        replacement = assessment
        if assessment.verdict == Verdict.different:
            if assessment.dimension == Dimension.reference_period and not (
                _has_explicit(TEMPORAL_RE, a) and _has_explicit(TEMPORAL_RE, b)
            ):
                replacement = assessment.model_copy(
                    update={
                        "verdict": Verdict.indeterminate,
                        "explanation": (
                            "Guardrail: an explicit temporal expression is missing on at least "
                            "one side, so a period difference cannot be established safely."
                        ),
                    }
                )
                warnings.append("reference_period_downgraded")
            elif assessment.dimension == Dimension.population and not (
                _has_explicit(POPULATION_RE, a) and _has_explicit(POPULATION_RE, b)
            ):
                replacement = assessment.model_copy(
                    update={
                        "verdict": Verdict.indeterminate,
                        "explanation": (
                            "Guardrail: an explicit population or geographic referent is missing "
                            "on at least one side, so a population difference is not supported."
                        ),
                    }
                )
                warnings.append("population_downgraded")
        guarded.append(replacement)
    return guarded, warnings


def evidence_is_exact(assessment: DimensionAssessment, a: Question, b: Question) -> bool:
    materials = {"a": _material(a), "b": _material(b)}
    for evidence in assessment.evidence:
        if evidence.side in {"a", "b"} and evidence.quote not in materials[evidence.side]:
            return False
        if evidence.side == "both" and not all(
            evidence.quote in material for material in materials.values()
        ):
            return False
        if evidence.side == "none" and evidence.quote:
            return False
    return True

