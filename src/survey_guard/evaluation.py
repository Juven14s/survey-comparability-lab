from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable

from .schemas import Dimension, DimensionAssessment, Pair, Verdict


@dataclass
class Counts:
    true_positive: int = 0
    false_positive: int = 0
    false_negative: int = 0
    true_negative: int = 0
    abstention: int = 0

    @property
    def precision(self) -> float | None:
        denominator = self.true_positive + self.false_positive
        return self.true_positive / denominator if denominator else None

    @property
    def recall(self) -> float | None:
        denominator = self.true_positive + self.false_negative
        return self.true_positive / denominator if denominator else None

    def as_dict(self) -> dict:
        return {
            "tp": self.true_positive,
            "fp": self.false_positive,
            "fn": self.false_negative,
            "tn": self.true_negative,
            "abstentions": self.abstention,
            "precision": self.precision,
            "recall": self.recall,
        }


def score_dimension(gold: Verdict, predicted: Verdict, counts: Counts) -> None:
    if predicted == Verdict.indeterminate:
        counts.abstention += 1
        if gold == Verdict.different:
            counts.false_negative += 1
        return
    gold_positive = gold == Verdict.different
    predicted_positive = predicted == Verdict.different
    if predicted_positive and gold_positive:
        counts.true_positive += 1
    elif predicted_positive and not gold_positive:
        counts.false_positive += 1
    elif not predicted_positive and gold_positive:
        counts.false_negative += 1
    else:
        counts.true_negative += 1


def evaluate_predictions(
    pairs: Iterable[Pair], predictions: dict[str, list[DimensionAssessment]]
) -> dict:
    totals: dict[Dimension, Counts] = defaultdict(Counts)
    n_pairs = 0
    for pair in pairs:
        n_pairs += 1
        gold = {assessment.dimension: assessment.verdict for assessment in pair.gold}
        predicted = {
            assessment.dimension: assessment.verdict
            for assessment in predictions[pair.id]
        }
        for dimension in Dimension:
            score_dimension(gold[dimension], predicted[dimension], totals[dimension])
    return {
        "pairs": n_pairs,
        "by_dimension": {
            dimension.value: totals[dimension].as_dict() for dimension in Dimension
        },
    }

