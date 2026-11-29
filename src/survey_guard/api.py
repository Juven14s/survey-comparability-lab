from __future__ import annotations

from importlib.resources import files

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .data import DEMO_PAIRS_PATH, app_pairs_path, load_pairs
from .llm import LlamaCppClient
from .methods import compare
from .reviews import append_review
from .schemas import ComparisonRequest, ComparisonResponse, ReviewReceipt, ReviewSubmission


app = FastAPI(
    title="Survey Comparability Lab",
    version="0.1.0",
    description="Human-in-the-loop warnings for cross-survey question comparisons.",
)
STATIC_DIR = files("survey_guard").joinpath("static")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(str(STATIC_DIR.joinpath("index.html")))


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/pairs")
def list_pairs() -> list[dict]:
    source = app_pairs_path()
    return [
        {
            "id": pair.id,
            "label": pair.label,
            "split": pair.split,
            "survey_a": pair.question_a.survey_programme,
            "year_a": pair.question_a.year,
            "survey_b": pair.question_b.survey_programme,
            "year_b": pair.question_b.year,
            "demo": source == DEMO_PAIRS_PATH,
        }
        for pair in load_pairs(source)
    ]


@app.get("/api/pairs/{pair_id}")
def get_pair(pair_id: str) -> dict:
    pair = next((item for item in load_pairs(app_pairs_path()) if item.id == pair_id), None)
    if not pair:
        raise HTTPException(status_code=404, detail="Pair not found")
    return pair.model_dump(mode="json")


@app.post("/api/compare", response_model=ComparisonResponse)
def compare_questions(request: ComparisonRequest) -> ComparisonResponse:
    try:
        return compare(request.question_a, request.question_b, request.method)
    except Exception as exc:
        if request.method in {"llm", "hybrid"}:
            raise HTTPException(
                status_code=503,
                detail=f"Local LLM unavailable or invalid response: {exc}",
            ) from exc
        raise


@app.get("/api/llm/health")
def llm_health() -> dict:
    client = LlamaCppClient(timeout=2)
    return {"available": client.health(), "model": client.model}


@app.post("/api/reviews", response_model=ReviewReceipt, status_code=201)
def create_review(submission: ReviewSubmission) -> ReviewReceipt:
    if not any(pair.id == submission.pair_id for pair in load_pairs(app_pairs_path())):
        raise HTTPException(status_code=404, detail="Pair not found")
    return append_review(submission)

