import json

import httpx

from survey_guard.cache import SqliteResponseCache
from survey_guard.llm import LlamaCppClient, SEMANTIC_DIMENSIONS
from survey_guard.schemas import Dimension, Verdict


def test_llm_prompt_excludes_harmonisation_metadata(energy_pair, tmp_path):
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        captured.update(payload)
        response_payload = {
            "assessments": {
                dimension.value: {
                    "verdict": "indeterminate",
                    "explanation": "Insufficient text.",
                    "evidence": [],
                }
                for dimension in SEMANTIC_DIMENSIONS
            }
        }
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(response_payload)}}]},
        )

    client = LlamaCppClient(
        transport=httpx.MockTransport(handler),
        cache=SqliteResponseCache(tmp_path / "prompt.sqlite3"),
    )
    results = client.compare(
        energy_pair.question_a,
        energy_pair.question_b,
        SEMANTIC_DIMENSIONS,
    )
    prompt = captured["messages"][-1]["content"]
    assert energy_pair.question_a.text in prompt
    assert energy_pair.question_b.responses_raw in prompt
    assert "g_en_pric" not in prompt
    assert "harmonis" not in prompt.lower()
    assert energy_pair.question_a.survey_programme not in prompt
    assert {item.dimension for item in results} == set(SEMANTIC_DIMENSIONS)
    assert all(item.verdict == Verdict.indeterminate for item in results)


def test_llm_requests_schema_constrained_json(energy_pair, tmp_path):
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content))
        content = {
            "assessments": {
                "concept": {
                    "verdict": "different",
                    "explanation": "Different judgement.",
                    "evidence": [{"side": "a", "quote": "switch off an unused appliance"}],
                }
            }
        }
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(content)}}]})

    client = LlamaCppClient(
        transport=httpx.MockTransport(handler),
        cache=SqliteResponseCache(tmp_path / "schema.sqlite3"),
    )
    result = client.compare(energy_pair.question_a, energy_pair.question_b, [Dimension.concept])
    assert captured["temperature"] == 0
    assert captured["seed"] == 42
    assert captured["response_format"]["type"] == "json_schema"
    assert result[0].verdict == Verdict.different

