from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import sys
import time
from pathlib import Path

from .data import load_pairs
from .evaluation import evaluate_predictions
from .llm import configured_model
from .methods import compare
from .schemas import Dimension


def validate() -> int:
    pairs = load_pairs()
    ids = [pair.id for pair in pairs]
    if len(pairs) != 50:
        raise ValueError(f"Expected 50 pairs, found {len(pairs)}")
    if len(ids) != len(set(ids)):
        raise ValueError("Pair IDs are not unique")
    if not any(pair.split == "test" for pair in pairs):
        raise ValueError("Test split is empty")
    print(f"Validated {len(pairs)} pairs ({sum(p.split == 'test' for p in pairs)} test).")
    return 0


def evaluate(method: str, split: str, output: str | None, workers: int = 1) -> int:
    pairs = [pair for pair in load_pairs() if split == "all" or pair.split == split]
    predictions = {}
    records = {}
    started = time.perf_counter()

    def run_pair(pair):
        return pair, compare(pair.question_a, pair.question_b, method)

    if workers == 1:
        completed = map(run_pair, pairs)
    else:
        executor = ThreadPoolExecutor(max_workers=workers)
        completed = executor.map(run_pair, pairs)

    try:
        for pair, result in completed:
            predictions[pair.id] = result.assessments
            records[pair.id] = {
                "label": pair.label,
                "latency_ms": result.latency_ms,
                "warnings": result.warnings,
                "assessments": [
                    assessment.model_dump(mode="json") for assessment in result.assessments
                ],
            }
    finally:
        if workers != 1:
            executor.shutdown(wait=True)
    metrics = evaluate_predictions(pairs, predictions)
    report = {
        "method": method,
        "split": split,
        "model": configured_model() if method in {"llm", "hybrid"} else None,
        "workers": workers,
        "wall_time_seconds": round(time.perf_counter() - started, 3),
        "metrics": metrics,
        "predictions": records,
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if output:
        Path(output).write_text(rendered + "\n", encoding="utf-8")
        print(json.dumps(metrics, ensure_ascii=False, indent=2))
        print(f"Full predictions written to {output}")
    else:
        print(rendered)
    return 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="survey-guard")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("validate")
    evaluation = subparsers.add_parser("evaluate")
    evaluation.add_argument("--method", choices=("rules", "llm", "hybrid"), default="rules")
    evaluation.add_argument("--split", choices=("all", "development", "test"), default="test")
    evaluation.add_argument("--output")
    evaluation.add_argument("--workers", type=int, default=1, choices=range(1, 5))
    args = parser.parse_args()
    if args.command == "validate":
        return validate()
    return evaluate(args.method, args.split, args.output, args.workers)


if __name__ == "__main__":
    raise SystemExit(main())

