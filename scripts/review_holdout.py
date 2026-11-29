"""Check blind annotations, record agreement, and score a frozen holdout."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook

from survey_guard.schemas import Dimension, Verdict

ROOT = Path(__file__).resolve().parents[1]
DIMENSIONS = tuple(d.value for d in Dimension)
VERDICTS = tuple(v.value for v in Verdict)
UNKNOWN = Verdict.indeterminate.value
POSITIVE = Verdict.different.value
NEGATIVE = Verdict.identical.value


def read_jsonl(path: Path) -> dict:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    keyed = {row["id"]: row for row in rows}
    if not rows or len(rows) != len(keyed):
        raise ValueError(f"{path}: empty file or repeated pair ID")
    return keyed


def save(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(content)


def exact_excerpt(quote: str, question: dict) -> bool:
    sources = (question["text"], question["responses_raw"])
    return bool(quote) and any(" ".join(quote.split()) in " ".join(s.split()) for s in sources)


def read_annotations(path: Path, pairs: dict, required: set) -> dict:
    with path.open("rb") as handle:
        book = load_workbook(handle, read_only=True, data_only=False)
        try:
            questions = list(book["Questions"].values)
            expected_questions = {
                (pid, p["question_a"]["text"], p["question_a"]["responses_raw"],
                 p["question_b"]["text"], p["question_b"]["responses_raw"])
                for pid, p in pairs.items()
            }
            if len(questions) != len(pairs) + 1 or set(questions[1:]) != expected_questions:
                raise ValueError(f"{path}: the Questions sheet differs from the frozen corpus")
            values = list(book["Annotations"].values)
        finally:
            book.close()
    if values[0] != ("Paire", "Dimension", "Verdict", "Justification", "Extrait A", "Extrait B"):
        raise ValueError(f"{path}: unexpected annotation columns")
    ratings = {}
    seen = set()
    all_keys = {(pid, dimension) for pid in pairs for dimension in DIMENSIONS}
    for pid, dim, label, reason, quote_a, quote_b in values[1:]:
        key = pid, dim
        if key in seen or key not in all_keys:
            raise ValueError(f"{path}: duplicate or invalid row {key}")
        seen.add(key)
        if key not in required:
            if any(value is not None for value in (label, reason, quote_a, quote_b)):
                raise ValueError(f"{path}: leave rows outside adjudication blank ({pid}, {dim})")
            continue
        if label not in VERDICTS or not isinstance(reason, str) or not reason.strip():
            raise ValueError(f"{path}: verdict or rationale missing or invalid ({pid}, {dim})")
        evidence = []
        for side, quote in (("a", quote_a), ("b", quote_b)):
            if quote is None and label == UNKNOWN:
                continue
            if not isinstance(quote, str) or not exact_excerpt(quote.strip(), pairs[pid][f"question_{side}"]):
                raise ValueError(f"{path}: excerpt {side.upper()} is missing or inexact ({pid}, {dim})")
            evidence.append({"side": side, "quote": quote.strip()})
        ratings[key] = {
            "dimension": dim, "verdict": label, "explanation": reason.strip(),
            "evidence": evidence, "provenance": "gold",
        }
    if seen != all_keys:
        raise ValueError(f"{path}: missing annotation rows {sorted(all_keys - seen)}")
    return ratings


def matrix(labels):
    counts = Counter(labels)
    return {a: {b: counts[a, b] for b in VERDICTS} for a in VERDICTS}


def agreement_summary(labels):
    table = matrix(labels)
    n = sum(sum(row.values()) for row in table.values())
    same = sum(table[label][label] for label in VERDICTS)
    expected = sum(
        sum(table[label].values()) * sum(table[other][label] for other in VERDICTS)
        for label in VERDICTS
    ) / n**2
    return {
        "count": n, "agree": same, "disagree": n - same, "agreement": same / n,
        "cohen_kappa": None if expected == 1 else (same / n - expected) / (1 - expected),
        "matrix_a_by_b": table,
    }


def reconcile(args) -> None:
    if args.a.resolve() == args.b.resolve():
        raise ValueError("Two separate reviewer workbooks are required")
    pairs = read_jsonl(args.pairs)
    keys = {(pid, dim) for pid in pairs for dim in DIMENSIONS}
    a = read_annotations(args.a, pairs, keys)
    b = read_annotations(args.b, pairs, keys)
    disagreements = {key for key in keys if a[key]["verdict"] != b[key]["verdict"]}
    report = {
        "pairs_sha256": hashlib.sha256(args.pairs.read_bytes()).hexdigest(),
        "by_dimension": {
            dim: agreement_summary(
                (a[pid, dim]["verdict"], b[pid, dim]["verdict"]) for pid in pairs
            ) for dim in DIMENSIONS
        },
        "disagreements": [
            {"pair_id": pid, "dimension": dim, "a": a[pid, dim], "b": b[pid, dim]}
            for pid, dim in sorted(disagreements)
        ],
    }
    if args.arbitration:
        resolved = read_annotations(args.arbitration, pairs, disagreements)
        for row in report["disagreements"]:
            row["resolution"] = resolved[row["pair_id"], row["dimension"]]
    else:
        resolved = {}
    if args.reference:
        if disagreements != resolved.keys():
            raise ValueError("Complete the arbitration workbook before exporting the reference")
        rows = []
        for pid, pair in pairs.items():
            gold = [resolved.get((pid, dim), a[pid, dim]) for dim in DIMENSIONS]
            rows.append({**pair, "label": pair["group"], "split": "test", "gold": gold})
        reference = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        save(args.reference, reference)
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        save(args.report, rendered)
    print(f"{len(pairs)} pairs, {len(keys)} judgements, {len(disagreements)} disagreements.")


def detection_summary(labels):
    table = matrix(labels)
    positives, negatives, unresolved = (table[v] for v in (POSITIVE, NEGATIVE, UNKNOWN))
    tp, fp = positives[POSITIVE], negatives[POSITIVE]
    fn = positives[NEGATIVE] + positives[UNKNOWN]
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": negatives[NEGATIVE],
        "abstentions": sum(row[UNKNOWN] for row in table.values()),
        "unverified_alerts": unresolved[POSITIVE],
        "unverified_identical": unresolved[NEGATIVE],
        "precision_on_determinate_reference": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "matrix_reference_by_prediction": table,
    }


def score(args) -> None:
    reference = read_jsonl(args.reference)
    report = json.loads(args.predictions.read_text(encoding="utf-8"))
    predictions = report["predictions"]
    if predictions.keys() != reference.keys():
        raise ValueError("Prediction and reference pair IDs do not match")
    rows = []
    for pid, pair in reference.items():
        gold = {item["dimension"]: item["verdict"] for item in pair["gold"]}
        items = predictions[pid]["assessments"]
        predicted = {item["dimension"]: item["verdict"] for item in items}
        if (len(pair["gold"]) != len(DIMENSIONS) or gold.keys() != set(DIMENSIONS)
                or len(items) != len(DIMENSIONS) or predicted.keys() != gold.keys()):
            raise ValueError(f"{pid}: expected one prediction per dimension")
        if (set(gold.values()) | set(predicted.values())) - set(VERDICTS):
            raise ValueError(f"{pid}: unexpected verdict")
        rows.extend((pair["group"], dim, gold[dim], predicted[dim]) for dim in DIMENSIONS)
    output = {
        "pairs": len(reference), "method": report["method"], "model": report.get("model"),
        "by_dimension": {
            d: detection_summary((g, p) for _, dim, g, p in rows if dim == d)
            for d in DIMENSIONS
        },
        "concept_by_group": {
            group: detection_summary((g, p) for key, dim, g, p in rows if key == group and dim == "concept")
            for group in sorted({row[0] for row in rows})
        },
    }
    save(args.output, json.dumps(output, ensure_ascii=False, indent=2) + "\n")
    print(f"Scored {len(reference)} pairs: {args.output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    operations = parser.add_subparsers(dest="operation", required=True)
    reconcile_parser = operations.add_parser("reconcile")
    reconcile_parser.add_argument("a", type=Path)
    reconcile_parser.add_argument("b", type=Path)
    reconcile_parser.add_argument("--pairs", type=Path, default=ROOT / "data/holdout/pairs.jsonl")
    reconcile_parser.add_argument("--arbitration", type=Path)
    reconcile_parser.add_argument("--reference", type=Path)
    reconcile_parser.add_argument("--report", type=Path)
    score_parser = operations.add_parser("score")
    score_parser.add_argument("reference", type=Path)
    score_parser.add_argument("predictions", type=Path)
    score_parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.operation == "reconcile":
            reconcile(args)
        else:
            score(args)
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f"{error}\n")
