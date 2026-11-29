from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

from .schemas import Pair


DEMO_PAIRS_PATH = Path(__file__).with_name("demo_pairs.jsonl")


def default_pairs_path() -> Path:
    configured = os.getenv("PAIRS_PATH")
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[2] / "data" / "processed" / "pairs.jsonl"


def app_pairs_path() -> Path:
    pilot = default_pairs_path()
    return pilot if os.getenv("PAIRS_PATH") or pilot.is_file() else DEMO_PAIRS_PATH


@lru_cache(maxsize=4)
def load_pairs(path: str | Path | None = None) -> tuple[Pair, ...]:
    source = Path(path) if path else default_pairs_path()
    if not source.exists():
        raise FileNotFoundError(
            f"Pair corpus not found at {source}. Run: python scripts/rebuild_corpus.py"
        )
    pairs: list[Pair] = []
    with source.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                pairs.append(Pair.model_validate_json(line))
            except Exception as exc:  # pragma: no cover - adds file context
                raise ValueError(f"Invalid pair on line {line_number}: {exc}") from exc
    return tuple(pairs)


def dump_pairs(pairs: list[Pair], path: str | Path) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        for pair in pairs:
            handle.write(json.dumps(pair.model_dump(mode="json"), ensure_ascii=False) + "\n")

