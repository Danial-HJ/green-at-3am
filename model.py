"""What does it cost to keep hydrogen green at 3 a.m.?

A small linear model. It picks the cheapest mix of wind power, solar power, electrolyzer and
hydrogen storage that delivers the same amount of hydrogen in every hour of a year.
The only thing we change between runs is the matching rule: over which period must our own green
power cover the power we use? EU rule: the same month until the end of 2029, the same hour from 2030.
"""
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd
import pyomo.environ as pyo

DATA = Path(__file__).resolve().parent / "data"
RULES = ["year", "month", "week", "day", "hour"]     # from loose to strict
CO2_PRICE = {2023: 84, 2024: 65, 2025: 74}          # EUR/t, mean of the German auctions


# ---------------------------------------------------------------- knobs (sources in the README)
@dataclass(frozen=True)
class Knobs:
    delivery_t_day: float = 10.0      # hydrogen delivered, the same amount every hour
    mwh_per_t: float = 55.0           # power the plant needs per tonne of hydrogen
    wind_eur_mwh: float = 70.0        # price of wind power, paid for every MWh the farm can make
    solar_eur_mwh: float = 50.0       # price of solar power, same deal
    grid_extra_eur_mwh: float = 5.0   # small levies and trading costs on top of the market price
    sales_limit: float = 0.20         # net power sales, at most 20 % of the power we use
    ely_eur_kw: float = 2000.0        # electrolyzer, installed
    ely_years: int = 20
    ely_upkeep: float = 0.03          # per year, share of the investment
    storage_eur_kg: float = 600.0     # buried steel tank, a salt cavern is about 40
    storage_years: int = 30
    storage_upkeep: float = 0.01
    interest: float = 0.07


STEEL_TANK = Knobs()
SALT_CAVERN = replace(STEEL_TANK, storage_eur_kg=40.0)


# ---------------------------------------------------------------- data
def load(year):
    """Hourly price, the output of 1 MW wind and 1 MW solar (0 to 1), and the "cheap hours".

    In a cheap hour the EU rule counts grid power as green at any time: the market price is
    at most 20 EUR/MWh, or below 0.36 times the CO2 price (Article 6).
    """
    raw = pd.read_csv(DATA / f"hourly_{year}.csv", parse_dates=["time"], index_col="time")
    hub = raw.wind_ms * (160 / 100) ** 0.20                          # wind speed at 160 m hub height
    wind = ((hub ** 3 - 3 ** 3) / (10.5 ** 3 - 3 ** 3)).clip(0, 1)   # simple power curve, 3 to 10.5 m/s
    wind = wind.where(hub < 25, 0) * 0.90                            # storm stop, 10 % losses
    cell = raw.temp_c + 0.031 * raw.sun_wm2                          # warm panels lose some output
    solar = (raw.sun_wm2 / 1000 * (1 - 0.0035 * (cell - 25)) * 0.86).clip(0, 1)
    cheap = (raw.price_eur_mwh <= 20) | (raw.price_eur_mwh < 0.36 * CO2_PRICE[year])
    return pd.DataFrame({"price": raw.price_eur_mwh, "wind": wind, "solar": solar, "cheap": cheap})


def periods(index, rule):
    """Gives every hour the number of its matching period."""
    day = (index.normalize() - index[0].normalize()).days.to_numpy()
    return {"year": np.zeros(len(index), int), "month": index.year * 12 + index.month,
            "week": day // 7, "day": day, "hour": np.arange(len(index))}[rule]


def yearly(cost, years, upkeep, interest):
    """Turns an investment into a yearly payment."""
    return cost * (interest / (1 - (1 + interest) ** -years) + upkeep)


SOURCES = ["own", "cheap", "borrowed", "storage"]


def main_source(hourly, data, k=STEEL_TANK):
    """Where did most of the hydrogen delivered in each hour come from? Gives 0 to 3, see SOURCES."""
    used = hourly.green + hourly.grid
    fresh = (used / k.mwh_per_t / (k.delivery_t_day / 24)).clip(upper=1)      # made in this very hour
    own, grid = (fresh * (part / used.where(used > 0, 1)) for part in (hourly.green, hourly.grid))
    shares = np.column_stack([own, grid.where(data.cheap, 0), grid.where(~data.cheap, 0), 1 - fresh])
    return pd.Series(shares.argmax(axis=1), index=hourly.index)


# ---------------------------------------------------------------- model
def solve(data, rule, k=STEEL_TANK):
    """Cheapest plant under one matching rule. Returns a summary and the hourly operation."""
    hours = range(len(data))
    price, wind, solar, cheap = (data[c].to_numpy() for c in ("price", "wind", "solar", "cheap"))
    need = k.delivery_t_day / 24                          # t per hour
    share = len(data) / 8760                              # lets the tests run on a few days

    m = pyo.ConcreteModel()
    size = dict(domain=pyo.NonNegativeReals)
    m.wind, m.solar, m.ely = pyo.Var(**size), pyo.Var(**size), pyo.Var(**size)     # MW
    m.storage = pyo.Var(**size)                                                    # t
    m.green = pyo.Var(hours, **size)      # own wind and solar power into the electrolyzer, MWh
    m.grid = pyo.Var(hours, **size)       # power bought from the grid, MWh
    m.sold = pyo.Var(hours, **size)       # own power sold to the grid, MWh
    m.level = pyo.Var(hours, **size)      # hydrogen in storage at the end of the hour, t

    # physics
    m.farm = pyo.Constraint(hours, rule=lambda m, t:
                            m.green[t] + m.sold[t] <= wind[t] * m.wind + solar[t] * m.solar)
    m.plant = pyo.Constraint(hours, rule=lambda m, t: m.green[t] + m.grid[t] <= m.ely)
    m.balance = pyo.Constraint(hours, rule=lambda m, t:
                               m.level[t] == m.level[t - 1 if t else len(data) - 1]
                               + (m.green[t] + m.grid[t]) / k.mwh_per_t - need)
    m.full = pyo.Constraint(hours, rule=lambda m, t: m.level[t] <= m.storage)

    # the rule: within each period, what we borrow from the grid must be covered by what we gave it
    # (hours with a very low market price are exempt, the yearly volume must match in any case)
    period = pd.Series(list(hours)).groupby(np.asarray(periods(data.index, rule))).apply(list)
    m.match = pyo.Constraint(range(len(period)), rule=lambda m, p:
                             sum(m.grid[t] for t in period.iloc[p] if not cheap[t])
                             <= sum(m.sold[t] for t in period.iloc[p]))
    bought, sold = sum(m.grid[t] for t in hours), sum(m.sold[t] for t in hours)
    used = need * len(data) * k.mwh_per_t
    m.volume = pyo.Constraint(expr=bought <= sold)
    m.no_trader = pyo.Constraint(expr=sold - bought <= k.sales_limit * used)

    # cost in thousand EUR
    m.cost_wind = pyo.Expression(expr=m.wind * float(wind.sum()) * k.wind_eur_mwh / 1000)
    m.cost_solar = pyo.Expression(expr=m.solar * float(solar.sum()) * k.solar_eur_mwh / 1000)
    m.cost_grid = pyo.Expression(expr=sum((price[t] + k.grid_extra_eur_mwh) * m.grid[t]
                                          - price[t] * m.sold[t] for t in hours) / 1000)
    m.cost_ely = pyo.Expression(
        expr=m.ely * share * yearly(k.ely_eur_kw, k.ely_years, k.ely_upkeep, k.interest))
    m.cost_storage = pyo.Expression(
        expr=m.storage * share * yearly(k.storage_eur_kg, k.storage_years, k.storage_upkeep, k.interest))
    m.cost = pyo.Objective(expr=m.cost_wind + m.cost_solar + m.cost_grid + m.cost_ely + m.cost_storage)

    solver = pyo.SolverFactory("appsi_highs")
    solver.highs_options = {"solver": "ipm"}              # fastest choice for this kind of model
    result = solver.solve(m)
    pyo.assert_optimal_termination(result)

    per_kg = 1 / (need * len(data))                       # thousand EUR per t = EUR per kg
    hourly = pd.DataFrame({name: [getattr(m, name)[t].value for t in hours]
                           for name in ("green", "grid", "sold", "level")}, index=data.index).clip(lower=0)
    summary = {"rule": rule, "eur_per_kg": pyo.value(m.cost) * per_kg,
               "power": pyo.value(m.cost_wind + m.cost_solar + m.cost_grid) * per_kg,
               "electrolyzer": pyo.value(m.cost_ely) * per_kg, "storage": pyo.value(m.cost_storage) * per_kg,
               "wind_mw": m.wind.value, "solar_mw": m.solar.value, "ely_mw": m.ely.value,
               "storage_t": m.storage.value, "grid_share": hourly.grid.sum() / used,
               "sold_share": hourly.sold.sum() / used}
    at_3am = main_source(hourly, data, k)[data.index.hour == 3]
    summary |= {f"nights_{name}": int((at_3am == i).sum()) for i, name in enumerate(SOURCES)}
    return summary, hourly
