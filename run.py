"""Press run. It solves every case, saves the results and draws the figures.

Cases: 5 matching rules x 3 weather years x 2 ways to store hydrogen = 30 small models.
"""
from pathlib import Path

import pandas as pd

import figures
import movie
from model import RULES, SALT_CAVERN, STEEL_TANK, load, solve

# ---------------------------------------------------------------- knobs
SOLVE_AGAIN = False      # False: draw from the saved results, True: solve all 30 cases (about 20 minutes)
YEARS = [2023, 2024, 2025]
PICTURE_YEAR = 2024      # its dark and calm December makes the point
STORAGES = {"steel tank": STEEL_TANK, "salt cavern": SALT_CAVERN}
RESULTS = Path(__file__).resolve().parent / "results"


def solve_case(case):
    """One model run. The hourly operation is only kept for the two cases we draw."""
    storage, year, rule = case
    summary, hourly = solve(load(year), rule, STORAGES[storage])
    if storage == "steel tank" and year == PICTURE_YEAR and rule in ("month", "hour"):
        RESULTS.mkdir(exist_ok=True)
        hourly.round(3).to_csv(RESULTS / f"hourly_{year}_{rule}.csv")
    print(f"{storage}, {year}, matched every {rule}: {summary['eur_per_kg']:.2f} EUR/kg", flush=True)
    return {"storage_type": storage, "year": year, **summary}


def save_costs(rows):
    pd.DataFrame(rows).round(4).to_csv(RESULTS / "costs.csv", index=False)


CASES = [(storage, year, rule) for storage in STORAGES for year in YEARS for rule in RULES]

if __name__ == "__main__":
    if SOLVE_AGAIN:
        save_costs([solve_case(case) for case in CASES])
    figures.draw_all()
    movie.draw()
