from __future__ import annotations

import time

from .llm import LlamaCppClient, SEMANTIC_DIMENSIONS
from .guardrails import apply_semantic_guardrails
from .rules import compare_with_rules, mechanical_assessments
from .schemas import ComparisonResponse, Question


def compare(
    a: Question,
    b: Question,
    method: str,
    llm: LlamaCppClient | None = None,
) -> ComparisonResponse:
    started = time.perf_counter()
    warnings: list[str] = []
    if method == "rules":
        assessments = compare_with_rules(a, b)
    elif method == "llm":
        client = llm or LlamaCppClient()
        assessments = client.compare(a, b)
        semantic = [item for item in assessments if item.dimension in SEMANTIC_DIMENSIONS]
        mechanical = [item for item in assessments if item.dimension not in SEMANTIC_DIMENSIONS]
        semantic, guardrail_warnings = apply_semantic_guardrails(semantic, a, b)
        assessments = semantic + mechanical
        warnings.extend(client.last_warnings)
        warnings.extend(guardrail_warnings)
        if client.last_cache_hit:
            warnings.append("llm_cache_hit")
    elif method == "hybrid":
        client = llm or LlamaCppClient()
        semantic = client.compare(a, b, SEMANTIC_DIMENSIONS)
        warnings.extend(client.last_warnings)
        semantic, guardrail_warnings = apply_semantic_guardrails(semantic, a, b)
        warnings.extend(guardrail_warnings)
        if client.last_cache_hit:
            warnings.append("llm_cache_hit")
        assessments = semantic + mechanical_assessments(a, b)
    else:
        raise ValueError(f"Unknown method: {method}")
    return ComparisonResponse(
        method=method,
        assessments=assessments,
        warnings=warnings,
        latency_ms=round((time.perf_counter() - started) * 1000, 2),
    )

