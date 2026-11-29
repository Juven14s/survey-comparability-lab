from __future__ import annotations

import pytest

from survey_guard.data import DEMO_PAIRS_PATH, default_pairs_path, load_pairs


@pytest.fixture(scope="session")
def pairs():
    if not default_pairs_path().is_file():
        pytest.skip("Pilot corpus not installed. See README.md to rebuild it.")
    load_pairs.cache_clear()
    return load_pairs()


@pytest.fixture(scope="session")
def energy_pair():
    return load_pairs(DEMO_PAIRS_PATH)[0]

