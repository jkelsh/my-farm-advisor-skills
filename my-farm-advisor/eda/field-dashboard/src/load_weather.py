from __future__ import annotations

import time
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests

from cache import load_cached, save_cache
from config import CACHE_DIR, GDD_BASE_TEMP, GDD_CAP_TEMP, RUNTIME_BASE, START_YEAR, END_YEAR


_API_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
_PARAMS = ["T2M", "T2M_MAX", "T2M_MIN", "PRECTOTCORR", "ALLSKY_SFC_SW_DWN", "RH2M"]


def _query_power(
    lat: float, lon: float, start: str, end: str
) -> pd.DataFrame | None:
    resp = requests.get(
        _API_URL,
        params={
            "parameters": ",".join(_PARAMS),
            "community": "AG",
            "longitude": lon,
            "latitude": lat,
            "start": start.replace("-", ""),
            "end": end.replace("-", ""),
            "format": "JSON",
        },
        timeout=120,
    )
    resp.raise_for_status()
    data = resp.json()

    param_data = data["properties"]["parameter"]
    first_param = list(param_data.keys())[0]
    dates = list(param_data[first_param].keys())

    records = []
    for d in dates:
        row = {"date": pd.to_datetime(d, format="%Y%m%d")}
        for p in _PARAMS:
            val = param_data.get(p, {}).get(d, -999.0)
            row[p] = val if val != -999.0 else None
        records.append(row)

    return pd.DataFrame(records)


def _gdd(tmax: float | None, tmin: float | None) -> float:
    if tmax is None or tmin is None:
        return 0.0
    avg = (tmax + tmin) / 2.0
    avg = min(avg, GDD_CAP_TEMP)
    return max(0.0, avg - GDD_BASE_TEMP)


def fetch_weather(
    field_id: str,
    field_gdf: gpd.GeoDataFrame,
    force: bool = False,
    grower_slug: str | None = None,
    farm_slug: str | None = None,
) -> pd.DataFrame:
    cache_path = CACHE_DIR / f"weather_{field_id}.csv"

    if not force:
        cached = load_cached(cache_path, parse_dates=["date"])
        if cached is not None and not cached.empty:
            if "gdd" in cached.columns:
                return cached
            cached["gdd"] = cached.apply(
                lambda r: _gdd(r.get("T2M_MAX"), r.get("T2M_MIN")), axis=1
            )
            save_cache(cached, cache_path)
            return cached

    if not force and grower_slug and farm_slug:
        pipeline_path = (
            RUNTIME_BASE / "growers" / grower_slug / "farms" / farm_slug
            / "fields" / field_id / "weather" / "daily_weather.csv"
        )
        if pipeline_path.exists():
            print(f"  [weather] Loading existing pipeline CSV: {pipeline_path}")
            df = pd.read_csv(pipeline_path, parse_dates=["date"])
            df["gdd"] = df.apply(
                lambda r: _gdd(r.get("T2M_MAX"), r.get("T2M_MIN")), axis=1
            )
            save_cache(df, cache_path)
            return df

    centroid = field_gdf.geometry.iloc[0].centroid
    lat, lon = round(centroid.y, 4), round(centroid.x, 4)

    start_str = f"{START_YEAR}0101"
    end_str = f"{END_YEAR}1231"

    print(f"  [weather] Fetching NASA POWER for ({lat}, {lon})...")
    df = _query_power(lat, lon, start_str, end_str)
    if df is None:
        return pd.DataFrame()

    df.insert(0, "field_id", field_id)
    df.insert(1, "lat", lat)
    df.insert(2, "lon", lon)
    df["gdd"] = df.apply(
        lambda r: _gdd(r.get("T2M_MAX"), r.get("T2M_MIN")), axis=1
    )

    time.sleep(0.5)

    save_cache(df, cache_path)
    return df
