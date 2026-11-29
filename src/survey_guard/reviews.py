from __future__ import annotations

import hashlib
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .schemas import ReviewReceipt, ReviewSubmission


_WRITE_LOCK = threading.Lock()


def default_reviews_path() -> Path:
    return Path(os.getenv("REVIEWS_PATH", "data/derived/reviews.jsonl"))


def append_review(submission: ReviewSubmission, path: str | Path | None = None) -> ReviewReceipt:
    target = Path(path) if path else default_reviews_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    stored_at = datetime.now(timezone.utc).isoformat()
    review_id = f"review_{uuid4().hex[:12]}"
    payload = submission.model_dump(mode="json")
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    record = {
        "review_id": review_id,
        "stored_at": stored_at,
        "payload_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        **payload,
    }
    with _WRITE_LOCK:
        with target.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
    return ReviewReceipt(review_id=review_id, stored_at=stored_at)

