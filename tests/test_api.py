from fastapi.testclient import TestClient

from survey_guard.api import app


client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_pair_list_and_detail():
    listing = client.get("/api/pairs")
    assert listing.status_code == 200
    assert len(listing.json()) == 50
    detail = client.get(f"/api/pairs/{listing.json()[0]['id']}")
    assert detail.status_code == 200
    assert detail.json()["question_a"]["text"]


def test_rules_comparison(energy_pair):
    response = client.post(
        "/api/compare",
        json={
            "question_a": energy_pair.question_a.model_dump(mode="json"),
            "question_b": energy_pair.question_b.model_dump(mode="json"),
            "method": "rules",
        },
    )
    assert response.status_code == 200
    assert len(response.json()["assessments"]) == 5


def test_index_serves_demo():
    response = client.get("/")
    assert response.status_code == 200
    assert "SurveyLens" in response.text

