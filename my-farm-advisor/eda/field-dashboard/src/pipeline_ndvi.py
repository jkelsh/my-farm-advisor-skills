from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

from cache import load_cached, save_cache
from config import CACHE_DIR, RUNTIME_BASE


def _scene_date_from_path(ndvi_path: Path) -> str:
    dir_name = ndvi_path.parent.name
    parts = dir_name.split("_")
    if len(parts) >= 2:
        return parts[-1]
    return "unknown"


def load_pipeline_ndvi(
    field_id: str,
    grower_slug: str,
    farm_slug: str,
    force: bool = False,
) -> pd.DataFrame:
    cache_path = CACHE_DIR / f"ndvi_{field_id}.csv"

    if not force:
        cached = load_cached(cache_path, parse_dates=["date"])
        if cached is not None and not cached.empty:
            return cached

    sentinel_root = (
        RUNTIME_BASE / "growers" / grower_slug / "farms" / farm_slug
        / "fields" / field_id / "satellite" / "sentinel"
    )

    if not sentinel_root.exists():
        return pd.DataFrame()

    records: list[dict] = []
    for year_dir in sorted(sentinel_root.iterdir()):
        if not year_dir.is_dir():
            continue
        try:
            year = int(year_dir.name)
        except ValueError:
            continue

        for scene_dir in sorted(year_dir.iterdir()):
            if not scene_dir.is_dir():
                continue

            ndvi_path = list(scene_dir.glob("*_ndvi.tif"))
            if not ndvi_path:
                continue
            ndvi_path = ndvi_path[0]

            scene_date = _scene_date_from_path(ndvi_path)

            try:
                with rasterio.open(ndvi_path) as src:
                    arr = src.read(1)
            except Exception:
                continue

            valid = arr[~np.isnan(arr)]
            valid = valid[valid != src.nodata] if src.nodata is not None else valid

            if valid.size == 0:
                continue

            records.append({
                "date": pd.to_datetime(scene_date, format="%Y%m%d"),
                "year": year,
                "cloud_cover": None,
                "product_title": f"sentinel_{scene_date}",
                "mean_ndvi": float(np.mean(valid)),
                "min_ndvi": float(np.min(valid)),
                "max_ndvi": float(np.max(valid)),
                "std_ndvi": float(np.std(valid)),
                "pixel_count": int(valid.size),
            })

    result = pd.DataFrame(records)
    if not result.empty:
        result = result.sort_values("date").reset_index(drop=True)

    save_cache(result, cache_path)
    return result
