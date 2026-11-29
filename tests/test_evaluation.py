from survey_guard.evaluation import Counts, evaluate_predictions, score_dimension
from survey_guard.rules import compare_with_rules
from survey_guard.schemas import Dimension, Verdict


def test_abstention_is_counted_separately():
    counts = Counts()
    score_dimension(Verdict.different, Verdict.indeterminate, counts)
    assert counts.abstention == 1
    assert counts.false_negative == 1


def test_rules_report_contains_raw_counts(pairs):
    test_pairs = [pair for pair in pairs if pair.split == "test"]
    predictions = {
        pair.id: compare_with_rules(pair.question_a, pair.question_b)
        for pair in test_pairs
    }
    report = evaluate_predictions(test_pairs, predictions)
    assert report["pairs"] == 11
    assert set(report["by_dimension"]) == {dimension.value for dimension in Dimension}
    assert report["by_dimension"]["concept"]["abstentions"] == 11

