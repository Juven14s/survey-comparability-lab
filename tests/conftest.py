from __future__ import annotations

import pytest

from survey_guard.data import load_pairs


@pytest.fixture(scope="session")
def pairs():
    load_pairs.cache_clear()
    return load_pairs()


@pytest.fixture(scope="session")
def energy_pair(pairs):
    return next(pair for pair in pairs if pair.label == "Energy Prices")

