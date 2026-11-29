from __future__ import annotations

import re
from dataclasses import dataclass

from .schemas import (
    Dimension,
    DimensionAssessment,
    Evidence,
    Question,
    Verdict,
)


OPTION_RE = re.compile(r"^\s*\(?\s*([-+]?\d+)\s*\)?\s*=\s*(.+?)\s*$", re.MULTILINE)
RANGE_RE = re.compile(r"\b(?:from\s+)?(\d+)\s+(?:to|–|-)\s+(\d+)\b", re.IGNORECASE)


def parse_response_options(raw: str) -> list[tuple[str, str]]:
    seen: set[str] = set()
    parsed: list[tuple[str, str]] = []
    for code, label in OPTION_RE.findall(raw or ""):
        normalized = str(int(code)) if code.lstrip("+-").isdigit() else code
        if normalized not in seen:
            parsed.append((normalized, label.strip()))
            seen.add(normalized)
    return parsed


def response_count(question: Question) -> int | None:
    if question.responses:
        return len({option.code for option in question.responses})
    parsed = parse_response_options(question.responses_raw)
    if parsed:
        return len(parsed)
    match = RANGE_RE.search(question.responses_raw or "")
    if match:
        start, end = map(int, match.groups())
        if 0 <= end - start <= 20:
            return end - start + 1
    return None


def _endpoint_score(label: str) -> int:
    text = re.sub(r"\s+", " ", label.lower()).strip()
    negative = (
        "not at all",
        "not a serious",
        "not very",
        "no reason",
        "never",
        "strongly disagree",
        "disagree strongly",
        "strongly against",
        "totally disagree",
        "not mentioned",
        "no",
    )
    positive = (
        "extremely",
        "completely",
        "a great deal",
        "very serious",
        "very worried",
        "strongly agree",
        "agree strongly",
        "strongly in favour",
        "totally agree",
        "very much reason",
        "always",
        "mentioned",
        "yes",
    )
    if any(token == text or token in text for token in negative):
        return -1
    if any(token == text or token in text for token in positive):
        return 1
    return 0


@dataclass(frozen=True)
class Direction:
    sign: int | None
    first: str | None
    last: str | None


def scale_direction(question: Question) -> Direction:
    options = [(o.code, o.label) for o in question.responses] or parse_response_options(
        question.responses_raw
    )
    if len(options) < 2:
        return Direction(None, None, None)
    first, last = options[0][1], options[-1][1]
    start_score, end_score = _endpoint_score(first), _endpoint_score(last)
    delta = end_score - start_score
    return Direction(1 if delta > 0 else -1 if delta < 0 else None, first, last)


def _mechanical_assessments(a: Question, b: Question) -> list[DimensionAssessment]:
    count_a, count_b = response_count(a), response_count(b)
    if count_a is None or count_b is None:
        count_verdict = Verdict.indeterminate
        count_explanation = "At least one response count could not be parsed safely."
    elif count_a == count_b:
        count_verdict = Verdict.identical
        count_explanation = f"Both instruments expose {count_a} parsed response options."
    else:
        count_verdict = Verdict.different
        count_explanation = f"The instruments expose {count_a} versus {count_b} parsed response options."

    dir_a, dir_b = scale_direction(a), scale_direction(b)
    if dir_a.sign is None or dir_b.sign is None:
        direction_verdict = Verdict.indeterminate
        direction_explanation = "The endpoint labels do not support a safe polarity inference."
    elif dir_a.sign == dir_b.sign:
        direction_verdict = Verdict.identical
        direction_explanation = "The coded endpoints progress in the same inferred direction."
    else:
        direction_verdict = Verdict.different
        direction_explanation = "The coded endpoints progress in opposite inferred directions."

    return [
        DimensionAssessment(
            dimension=Dimension.scale_direction,
            verdict=direction_verdict,
            explanation=direction_explanation,
            evidence=[
                Evidence(side="a", quote=f"{dir_a.first or '?'} → {dir_a.last or '?'}"),
                Evidence(side="b", quote=f"{dir_b.first or '?'} → {dir_b.last or '?'}"),
            ],
            provenance="rule",
        ),
        DimensionAssessment(
            dimension=Dimension.response_count,
            verdict=count_verdict,
            explanation=count_explanation,
            evidence=[
                Evidence(side="a", quote=f"{count_a if count_a is not None else '?'} options"),
                Evidence(side="b", quote=f"{count_b if count_b is not None else '?'} options"),
            ],
            provenance="rule",
        ),
    ]


def compare_with_rules(a: Question, b: Question) -> list[DimensionAssessment]:
    unknowns = [
        DimensionAssessment(
            dimension=dimension,
            verdict=Verdict.indeterminate,
            explanation="This rules baseline deliberately abstains on semantic dimensions.",
            evidence=[],
            provenance="rule",
        )
        for dimension in (
            Dimension.concept,
            Dimension.population,
            Dimension.reference_period,
        )
    ]
    return unknowns + _mechanical_assessments(a, b)


def mechanical_assessments(a: Question, b: Question) -> list[DimensionAssessment]:
    return _mechanical_assessments(a, b)

