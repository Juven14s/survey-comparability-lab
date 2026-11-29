import json

from fastapi.testclient import TestClient

from survey_guard.api import app
from survey_guard.data import DEMO_PAIRS_PATH
from survey_guard.reviews import append_review
from survey_guard.schemas import ReviewSubmission


def submission(pair_id):
    return ReviewSubmission.model_validate(
        {
            "pair_id": pair_id,
            "method": "hybrid",
            "items": [
                {
                    "dimension": "concept",
                    "model_verdict": "indeterminate",
                    "decision": "reject",
                    "corrected_verdict": "different",
                    "note": "Behaviour and perceived affordability differ.",
                }
            ],
        }
    )


def test_review_journal_is_append_only_and_hashed(tmp_path, energy_pair):
    target = tmp_path / "reviews.jsonl"
    receipt = append_review(submission(energy_pair.id), target)
    record = json.loads(target.read_text(encoding="utf-8"))
    assert receipt.review_id == record["review_id"]
    assert len(record["payload_sha256"]) == 64
    assert record["items"][0]["corrected_verdict"] == "different"


def test_review_api_rejects_unknown_pair(tmp_path, monkeypatch):
    monkeypatch.setenv("REVIEWS_PATH", str(tmp_path / "reviews.jsonl"))
    response = TestClient(app).post(
        "/api/reviews", json=submission("missing-pair").model_dump(mode="json")
    )
    assert response.status_code == 404


def test_review_api_persists_valid_review(tmp_path, monkeypatch, energy_pair):
    target = tmp_path / "reviews.jsonl"
    monkeypatch.setenv("REVIEWS_PATH", str(target))
    monkeypatch.setenv("PAIRS_PATH", str(DEMO_PAIRS_PATH))
    response = TestClient(app).post(
        "/api/reviews", json=submission(energy_pair.id).model_dump(mode="json")
    )
    assert response.status_code == 201
    assert response.json()["review_id"].startswith("review_")
    assert target.exists()

