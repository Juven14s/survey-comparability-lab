from __future__ import annotations

import json
import os
from typing import Iterable

import httpx

from .cache import SqliteResponseCache
from .guardrails import evidence_is_exact
from .schemas import Dimension, DimensionAssessment, Evidence, Question, Verdict


SEMANTIC_DIMENSIONS = (
    Dimension.concept,
    Dimension.population,
    Dimension.reference_period,
)

PROMPT_VERSION = "semantic-v2"
DEFAULT_LLM_MODEL = "Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M"


def configured_model() -> str:
    return os.getenv("LLM_MODEL") or DEFAULT_LLM_MODEL

SYSTEM_PROMPT = """You audit comparability between two survey instruments.
Return only JSON matching the supplied schema. Judge only from the supplied question
texts and response options. Never infer context from a survey name or outside knowledge.

Dimension definitions:
- concept: compare the psychological act or construct elicited (feeling, judgement,
  behaviour, belief, intention), not merely the shared topic words.
- population: compare only explicitly named people, social groups or geographic scope.
- reference_period: compare only explicit time windows or temporal frames.
- scale_direction: follow the numeric codes from the first substantive endpoint to the
  last and decide whether both scales move toward the same semantic pole.
- response_count: count the substantive response positions shown on each side.

Use 'indeterminate' whenever the required evidence is absent on either side. A
harmonisable difference is still a difference. Evidence quotes must be exact, short
substrings from A or B. Keep explanations concise."""

FEW_SHOT_MESSAGES = [
    {
        "role": "user",
        "content": (
            "Assess concept, population and reference_period.\n\n"
            "QUESTION A\nText: If you were to buy a large electrical appliance, how likely "
            "is it that you would buy one of the most energy efficient ones?\n\n"
            "QUESTION B\nText: If you were to buy a large electrical appliance, how likely "
            "is it that you would buy one of the most energy efficient ones?"
        ),
    },
    {
        "role": "assistant",
        "content": json.dumps(
            {
                "assessments": {
                    "concept": {
                        "verdict": "identical",
                        "explanation": "Both ask the same hypothetical purchase likelihood.",
                        "evidence": [
                            {"side": "both", "quote": "how likely is it that you would buy"}
                        ],
                    },
                    "population": {
                        "verdict": "indeterminate",
                        "explanation": "No population is explicitly named.",
                        "evidence": [],
                    },
                    "reference_period": {
                        "verdict": "identical",
                        "explanation": "Both use the same hypothetical future frame.",
                        "evidence": [{"side": "both", "quote": "If you were to buy"}],
                    },
                }
            },
            ensure_ascii=False,
        ),
    },
    {
        "role": "user",
        "content": (
            "Assess concept, population and reference_period.\n\n"
            "QUESTION A\nText: Do you approve or disapprove of nature protection associations?\n\n"
            "QUESTION B\nText: Do you approve or disapprove of the ecology movement?"
        ),
    },
    {
        "role": "assistant",
        "content": json.dumps(
            {
                "assessments": {
                    "concept": {
                        "verdict": "different",
                        "explanation": "The attitude is the same, but the named object differs.",
                        "evidence": [
                            {"side": "a", "quote": "nature protection associations"},
                            {"side": "b", "quote": "the ecology movement"},
                        ],
                    },
                    "population": {
                        "verdict": "indeterminate",
                        "explanation": "No population is explicitly named.",
                        "evidence": [],
                    },
                    "reference_period": {
                        "verdict": "indeterminate",
                        "explanation": "Neither question states a time window.",
                        "evidence": [],
                    },
                }
            },
            ensure_ascii=False,
        ),
    },
]


def _schema(dimensions: Iterable[Dimension]) -> dict:
    names = [dimension.value for dimension in dimensions]
    assessment = {
        "type": "object",
        "properties": {
            "verdict": {
                "type": "string",
                "enum": [v.value for v in Verdict],
            },
            "explanation": {"type": "string", "minLength": 1, "maxLength": 260},
            "evidence": {
                "type": "array",
                "maxItems": 2,
                "items": {
                    "type": "object",
                    "properties": {
                        "side": {
                            "type": "string",
                            "enum": ["a", "b", "both", "none"],
                        },
                        "quote": {"type": "string", "maxLength": 180},
                    },
                    "required": ["side", "quote"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["verdict", "explanation", "evidence"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {
            "assessments": {
                "type": "object",
                "properties": {name: assessment for name in names},
                "required": names,
                "additionalProperties": False,
            }
        },
        "required": ["assessments"],
        "additionalProperties": False,
    }


def _question_block(side: str, question: Question) -> str:
    return (
        f"QUESTION {side}\n"
        f"Text: {question.text}\n"
        f"Response options:\n{question.responses_raw.strip()}"
    )


class LlamaCppClient:
    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        transport: httpx.BaseTransport | None = None,
        cache: SqliteResponseCache | None = None,
        use_few_shot: bool | None = None,
    ) -> None:
        self.base_url = (base_url or os.getenv("LLM_BASE_URL", "http://localhost:8080/v1")).rstrip("/")
        self.model = model or configured_model()
        self.client = httpx.Client(
            timeout=timeout or float(os.getenv("LLM_TIMEOUT_SECONDS", "120")),
            transport=transport,
        )
        self.cache = cache or SqliteResponseCache()
        configured_few_shot = os.getenv("LLM_FEW_SHOT", "1").lower() not in {"0", "false", "no"}
        self.use_few_shot = configured_few_shot if use_few_shot is None else use_few_shot
        self.last_cache_hit = False
        self.last_warnings: list[str] = []

    def health(self) -> bool:
        health_url = self.base_url.removesuffix("/v1") + "/health"
        try:
            return self.client.get(health_url).status_code == 200
        except httpx.HTTPError:
            return False

    def compare(
        self,
        a: Question,
        b: Question,
        dimensions: Iterable[Dimension] = tuple(Dimension),
    ) -> list[DimensionAssessment]:
        dimensions = tuple(dimensions)
        self.last_warnings = []
        prompt = (
            "Assess exactly these dimensions: "
            + ", ".join(d.value for d in dimensions)
            + ".\n\n"
            + _question_block("A", a)
            + "\n\n"
            + _question_block("B", b)
        )
        cache_material = {
            "prompt_version": PROMPT_VERSION,
            "model": self.model,
            "dimensions": [dimension.value for dimension in dimensions],
            "few_shot": self.use_few_shot,
            "system": SYSTEM_PROMPT,
            "question_a": {"text": a.text, "responses": a.responses_raw},
            "question_b": {"text": b.text, "responses": b.responses_raw},
        }
        cache_key = self.cache.key(cache_material)
        content = self.cache.get(cache_key)
        self.last_cache_hit = content is not None
        fresh_content = content is None
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        if self.use_few_shot and set(dimensions) == set(SEMANTIC_DIMENSIONS):
            messages.extend(FEW_SHOT_MESSAGES)
        messages.append({"role": "user", "content": prompt})
        if content is None:
            response = self.client.post(
                f"{self.base_url}/chat/completions",
                json={
                    "model": self.model,
                    "temperature": 0,
                    "seed": 42,
                    "max_tokens": 1200,
                    "messages": messages,
                    "response_format": {
                        "type": "json_schema",
                        "schema": _schema(dimensions),
                    },
                },
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        payload = json.loads(content)
        results = [
            DimensionAssessment(
                dimension=dimension,
                verdict=item["verdict"],
                explanation=item["explanation"],
                evidence=[Evidence.model_validate(e) for e in item.get("evidence", [])],
                provenance="llm",
            )
            for dimension, item in payload["assessments"].items()
        ]
        found = {result.dimension for result in results}
        expected = set(dimensions)
        if found != expected:
            raise ValueError(f"LLM returned wrong dimensions: {found ^ expected}")
        sanitized: list[DimensionAssessment] = []
        for result in results:
            valid_evidence = [
                evidence
                for evidence in result.evidence
                if evidence_is_exact(
                    result.model_copy(update={"evidence": [evidence]}), a, b
                )
            ]
            if len(valid_evidence) != len(result.evidence):
                self.last_warnings.append(f"invalid_evidence_removed:{result.dimension.value}")
            if result.verdict == Verdict.different and not valid_evidence:
                result = result.model_copy(
                    update={
                        "verdict": Verdict.indeterminate,
                        "explanation": (
                            "Guardrail: the model did not provide an exact supporting source "
                            "excerpt, so the difference is not retained."
                        ),
                        "evidence": [],
                    }
                )
                self.last_warnings.append(f"unsupported_difference_downgraded:{result.dimension.value}")
            else:
                result = result.model_copy(update={"evidence": valid_evidence})
            sanitized.append(result)
        results = sanitized
        if fresh_content:
            self.cache.put(cache_key, content)
        return results

