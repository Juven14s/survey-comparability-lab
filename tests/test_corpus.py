from survey_guard.schemas import Dimension, Verdict


def test_corpus_has_50_unique_pairs(pairs):
    assert len(pairs) == 50
    assert len({pair.id for pair in pairs}) == 50


def test_repeated_labels_never_cross_splits(pairs):
    label_splits = {}
    for pair in pairs:
        label_splits.setdefault(pair.label, set()).add(pair.split)
    assert all(len(splits) == 1 for splits in label_splits.values())


def test_test_split_is_grouped_and_nonempty(pairs):
    test = [pair for pair in pairs if pair.split == "test"]
    assert len(test) == 11
    assert {pair.label for pair in test} == {
        "Climate Change Cause",
        "Energy Prices",
        "Ethical Product Purchase",
        "Global Warming Perception",
        "Most Important Environmental Problem",
        "Personal Responsibility for Climate Change",
        "Science Will Solve Environmental Problems",
        "Water Pollution Worries",
    }


def test_energy_price_gold_has_three_expected_warnings(pairs):
    energy_pair = next(pair for pair in pairs if pair.label == "Energy Prices")
    gold = {item.dimension: item.verdict for item in energy_pair.gold}
    assert gold[Dimension.concept] == Verdict.different
    assert gold[Dimension.scale_direction] == Verdict.different
    assert gold[Dimension.response_count] == Verdict.different


def test_every_pair_has_source_links_and_five_gold_dimensions(pairs):
    for pair in pairs:
        assert pair.question_a.source_url.startswith("https://")
        assert pair.question_b.source_url.startswith("https://")
        assert {item.dimension for item in pair.gold} == set(Dimension)

