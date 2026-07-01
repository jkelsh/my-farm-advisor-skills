from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

from config import GROWERS, RUNTIME_BASE

_SCRIPTS = RUNTIME_BASE / "src" / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from lib.paths import (  # noqa: E402
    farm_boundary_path,
    farm_cdl_full_composition_path,
    farm_cdl_rotation_path,
    farm_weather_path,
)


def load_boundaries() -> dict[str, gpd.GeoDataFrame]:
    result: dict[str, gpd.GeoDataFrame] = {}
    for g_slug, f_slug in GROWERS:
        path = farm_boundary_path(g_slug, f_slug)
        result[g_slug] = gpd.read_file(path)
    return result


def load_cdl_composition() -> dict[str, pd.DataFrame]:
    result: dict[str, pd.DataFrame] = {}
    for g_slug, f_slug in GROWERS:
        path = farm_cdl_full_composition_path(g_slug, f_slug)
        result[g_slug] = pd.read_csv(path)
    return result


def load_cdl_rotation() -> dict[str, pd.DataFrame]:
    result: dict[str, pd.DataFrame] = {}
    for g_slug, f_slug in GROWERS:
        path = farm_cdl_rotation_path(g_slug, f_slug)
        result[g_slug] = pd.read_csv(path)
    return result


def load_weather() -> dict[str, pd.DataFrame]:
    result: dict[str, pd.DataFrame] = {}
    for g_slug, f_slug in GROWERS:
        path = farm_weather_path(g_slug, f_slug)
        df = pd.read_csv(path, parse_dates=["date"])
        result[g_slug] = df
    return result


def validate_data(
    boundaries: dict[str, gpd.GeoDataFrame],
    cdl: dict[str, pd.DataFrame],
    weather: dict[str, pd.DataFrame],
) -> None:
    for g_slug, _ in GROWERS:
        bdf = boundaries[g_slug]
        assert "field_id" in bdf.columns, f"{g_slug}: field_id missing from boundaries"
        n = len(bdf)
        assert 1 <= n <= 50, f"{g_slug}: unexpected {n} fields"
        cdf = cdl[g_slug]
        assert "field_id" in cdf.columns
        assert "year" in cdf.columns
        wdf = weather[g_slug]
        assert "field_id" in wdf.columns
        assert "date" in wdf.columns
        assert "T2M" in wdf.columns
        assert "PRECTOTCORR" in wdf.columns
        print(f"  {g_slug}: {n} fields, {len(cdf)} CDL rows, {len(wdf)} weather rows")
