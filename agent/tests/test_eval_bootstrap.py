"""The bootstrap and Wilson intervals (M6-P52)."""

from __future__ import annotations

import pytest

from governance_eval import bootstrap
from governance_sim.cases import load_seeds


def share(xs):
    return sum(xs) / len(xs)


def test_the_seed_is_in_the_reproducibility_file():
    assert load_seeds()["final_bootstrap"] == 43


def test_deterministic_for_a_seed_and_contains_its_point():
    data = [1] * 70 + [0] * 30
    a = bootstrap.interval(data, share, seed=43, resamples=2000)
    assert a == bootstrap.interval(data, share, seed=43, resamples=2000)
    assert a["low"] <= a["point"] == 0.7 <= a["high"]
    assert a["resamples"] == 2000 and not a["degenerate"]


def test_an_all_correct_sample_is_degenerate():
    a = bootstrap.interval([1] * 30, share, seed=43, resamples=500)
    assert (a["point"], a["low"], a["high"], a["degenerate"]) == (1.0, 1.0, 1.0, True)


def test_undefined_resamples_are_dropped_and_counted():
    data = [None] * 9 + [1]

    def defined(xs):
        vals = [x for x in xs if x is not None]
        return sum(vals) / len(vals) if vals else None

    a = bootstrap.interval(data, defined, seed=43, resamples=1000)
    assert a["undefined_resamples"] > 0


def test_wilson_known_answer():
    w = bootstrap.wilson(30, 30)
    assert (w["point"], w["low"], w["high"]) == (1.0, 0.8865, 1.0)
    assert w["method"].startswith("Wilson")
    w = bootstrap.wilson(5, 10)
    assert w["low"] == pytest.approx(0.2366, abs=1e-4) and w["high"] == pytest.approx(
        0.7634, abs=1e-4
    )
    with pytest.raises(ValueError):
        bootstrap.wilson(3, 2)
