"""Quick checks on three weeks of data. They run on GitHub after every change."""
import sys
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from model import STEEL_TANK, load, solve, yearly  # noqa: E402

THREE_WEEKS = load(2024).loc["2024-12-01":"2024-12-21"]


@lru_cache
def run(rule):
    return solve(THREE_WEEKS, rule)


def test_hand_calculation():
    """Wind that always blows needs no storage, and the cost fits on a napkin."""
    index = pd.date_range("2024-01-01", periods=240, freq="h")
    steady = pd.DataFrame({"price": 80.0, "wind": 1.0, "solar": 0.0, "cheap": False}, index=index)
    summary, _ = solve(steady, "hour", replace(STEEL_TANK, sales_limit=0.0))
    k = STEEL_TANK
    power = k.mwh_per_t * k.wind_eur_mwh / 1000
    electrolyzer = k.mwh_per_t * yearly(k.ely_eur_kw, k.ely_years, k.ely_upkeep, k.interest) / 8760
    assert abs(summary["eur_per_kg"] - (power + electrolyzer)) < 0.01
    assert summary["storage_t"] < 0.05


def test_every_hour_is_delivered():
    for rule in ("month", "hour"):
        _, hourly = run(rule)
        made = (hourly.green + hourly.grid) / STEEL_TANK.mwh_per_t
        out = hourly.level.shift(1, fill_value=hourly.level.iloc[-1]) + made - hourly.level
        assert np.allclose(out, STEEL_TANK.delivery_t_day / 24, atol=1e-3)


def test_hourly_rule_never_borrows():
    _, hourly = run("hour")
    borrowed = (hourly.grid - hourly.sold)[~THREE_WEEKS.cheap]
    assert borrowed.max() < 0.01


def test_stricter_is_never_cheaper():
    costs = [run(rule)[0]["eur_per_kg"] for rule in ("month", "week", "day", "hour")]
    assert all(strict >= loose - 0.001 for loose, strict in zip(costs, costs[1:]))
