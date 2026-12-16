"""Downloads one year of hourly weather and power prices and saves them as a small CSV.

Weather : Open-Meteo historical weather API (blend of ECMWF IFS and ERA5), CC BY 4.0
Prices  : Bundesnetzagentur | SMARD.de, day-ahead price Germany/Luxembourg, CC BY 4.0

You only need this file to add another year. The years we use are already in the data folder.
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------- knobs
YEARS = [2023, 2024, 2025]
LAT, LON = 51.39, 11.87        # Bad Lauchstaedt, Saxony-Anhalt
TILT, AZIMUTH = 35, 0          # solar panels: 35 degrees, facing south
DATA = Path(__file__).resolve().parent / "data"
SMARD = "https://www.smard.de/app/chart_data/4169/DE"


def read_json(url):
    with urllib.request.urlopen(url, timeout=60) as reply:
        return json.load(reply)


def weather(year):
    """Hourly wind, sun on the panel and temperature, in UTC."""
    query = urllib.parse.urlencode({
        "latitude": LAT, "longitude": LON,
        "start_date": f"{year - 1}-12-31", "end_date": f"{year + 1}-01-01",
        "hourly": "wind_speed_100m,global_tilted_irradiance,temperature_2m",
        "tilt": TILT, "azimuth": AZIMUTH, "wind_speed_unit": "ms"})
    hourly = read_json(f"https://archive-api.open-meteo.com/v1/archive?{query}")["hourly"]
    table = pd.DataFrame(hourly)
    table.index = pd.to_datetime(table.pop("time"), utc=True)
    table.columns = ["wind_ms", "sun_wm2", "temp_c"]
    # the sun value at 12:00 is the mean from 11:00 to 12:00, we label each hour by its start
    table["sun_wm2"] = table["sun_wm2"].shift(-1)
    return table


def prices(year):
    """Hourly day-ahead price, in UTC. SMARD stores one file per week."""
    first = pd.Timestamp(year - 1, 12, 31, 23, tz="UTC")
    last = first + pd.DateOffset(years=1)
    values = {}
    for week in read_json(f"{SMARD}/index_hour.json")["timestamps"]:
        start = pd.Timestamp(week, unit="ms", tz="UTC")
        if start < last and start + pd.Timedelta(days=8) > first:
            values.update(dict(read_json(f"{SMARD}/4169_DE_hour_{week}.json")["series"]))
            time.sleep(0.05)
    table = pd.Series(values, name="price_eur_mwh", dtype=float)
    table.index = pd.to_datetime(table.index, unit="ms", utc=True)
    return table


def build(year):
    """One calendar year in winter time (UTC+1) all year, which avoids the 23 and 25 hour days."""
    table = weather(year).join(prices(year), how="left")
    table.index = table.index.tz_convert("Etc/GMT-1").tz_localize(None)
    table = table[table.index.year == year].rename_axis("time")
    gaps = int(table.isna().any(axis=1).sum())
    if gaps > 24:
        raise ValueError(f"{year}: {gaps} hours with missing values")
    return table.interpolate().round(2), gaps


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    for year in YEARS:
        table, gaps = build(year)
        table.to_csv(DATA / f"hourly_{year}.csv")
        print(f"{year}: {len(table)} hours, {gaps} gaps filled, "
              f"mean price {table.price_eur_mwh.mean():.1f} EUR/MWh, mean wind {table.wind_ms.mean():.1f} m/s")
