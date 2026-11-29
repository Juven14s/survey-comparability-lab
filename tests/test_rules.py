from survey_guard.rules import compare_with_rules, response_count, scale_direction
from survey_guard.schemas import Dimension, Verdict


def test_energy_price_mechanical_warnings(energy_pair):
    predictions = {
        item.dimension: item.verdict
        for item in compare_with_rules(energy_pair.question_a, energy_pair.question_b)
    }
    assert predictions[Dimension.scale_direction] == Verdict.different
    assert predictions[Dimension.response_count] == Verdict.different
    assert predictions[Dimension.concept] == Verdict.indeterminate


def test_response_counts_from_explicit_options(energy_pair):
    assert response_count(energy_pair.question_a) == 4
    assert response_count(energy_pair.question_b) == 5


def test_direction_uses_coded_endpoint_order(energy_pair):
    assert scale_direction(energy_pair.question_a).sign == -1
    assert scale_direction(energy_pair.question_b).sign == 1

