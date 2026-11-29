from survey_guard.guardrails import apply_semantic_guardrails, evidence_is_exact
from survey_guard.schemas import Dimension, DimensionAssessment, Evidence, Verdict


def assessment(dimension, verdict, evidence=None):
    return DimensionAssessment(
        dimension=dimension,
        verdict=verdict,
        explanation="Model judgement.",
        evidence=evidence or [],
        provenance="llm",
    )


def test_period_difference_requires_explicit_time_on_both_sides(energy_pair):
    guarded, warnings = apply_semantic_guardrails(
        [assessment(Dimension.reference_period, Verdict.different)],
        energy_pair.question_a,
        energy_pair.question_b,
    )
    assert guarded[0].verdict == Verdict.indeterminate
    assert warnings == ["reference_period_downgraded"]


def test_population_difference_requires_explicit_referents_on_both_sides(pairs):
    ethical = next(pair for pair in pairs if pair.label == "Ethical Product Purchase")
    guarded, warnings = apply_semantic_guardrails(
        [assessment(Dimension.population, Verdict.different)],
        ethical.question_a,
        ethical.question_b,
    )
    assert guarded[0].verdict == Verdict.indeterminate
    assert warnings == ["population_downgraded"]


def test_exact_evidence_validation(energy_pair):
    valid = assessment(
        Dimension.concept,
        Verdict.different,
        [Evidence(side="a", quote="how serious a problem")],
    )
    invalid = assessment(
        Dimension.concept,
        Verdict.different,
        [Evidence(side="a", quote="invented quotation")],
    )
    assert evidence_is_exact(valid, energy_pair.question_a, energy_pair.question_b)
    assert not evidence_is_exact(invalid, energy_pair.question_a, energy_pair.question_b)

