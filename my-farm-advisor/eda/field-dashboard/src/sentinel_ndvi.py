from __future__ import annotations

import os
import tempfile
import zipfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.mask import mask
from sentinelsat import SentinelAPI, geojson_to_wkt, read_geojson

from cache import load_cached, save_cache
from config import CACHE_DIR, RUNTIME_BASE, SENTINEL2_CLOUD_MAX, START_YEAR, END_YEAR


def _fail_if_no_credentials() -> None:
    missing = []
    if not os.environ.get("COPERNICUS_USERNAME"):
        missing.append("COPERNICUS_USERNAME")
    if not os.environ.get("COPERNICUS_PASSWORD"):
        missing.append("COPERNICUS_PASSWORD")
    if missing:
        raise SystemExit(
            f"ERROR: Copernicus credentials not set. "
            f"Export {', '.join(missing)} as environment variables."
        )


def _find_band_jp2(safe_dir: Path, band: str, resolution: str = "10m") -> Path:
    pattern = f"*_{band}_{resolution}.jp2"
    matches = list(safe_dir.rglob(pattern))
    if not matches:
        raise FileNotFoundError(f"Could not find {pattern} under {safe_dir}")
    return matches[0]


def _scene_ndvi_stats(
    safe_dir: Path, field_gdf: gpd.GeoDataFrame
) -> dict | None:
    red_path = _find_band_jp2(safe_dir, "B04", "10m")
    nir_path = _find_band_jp2(safe_dir, "B08", "10m")

    with rasterio.open(red_path) as src:
        red = src.read(1).astype("float32")
        profile = src.profile
        crs = src.crs

    with rasterio.open(nir_path) as src:
        nir = src.read(1).astype("float32")

    denom = nir + red
    ndvi = np.where(denom > 0, (nir - red) / denom, np.nan).astype("float32")

    profile.update(dtype="float32", count=1, nodata=np.nan, compress="lzw")

    with tempfile.NamedTemporaryFile(suffix=".tif", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        with rasterio.open(tmp_path, "w", **profile) as dst:
            dst.write(ndvi, 1)

        field_proj = field_gdf.to_crs(crs)
        geom = [field_proj.geometry.iloc[0].__geo_interface__]

        with rasterio.open(tmp_path) as src:
            out_image, _ = mask(src, geom, crop=True, nodata=np.nan)

        valid = out_image[0][~np.isnan(out_image[0])]
        if valid.size == 0:
            return None

        return {
            "mean_ndvi": float(np.mean(valid)),
            "min_ndvi": float(np.min(valid)),
            "max_ndvi": float(np.max(valid)),
            "std_ndvi": float(np.std(valid)),
            "pixel_count": int(valid.size),
        }
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def fetch_ndvi_time_series(
    field_id: str,
    field_gdf: gpd.GeoDataFrame,
    geojson_path: str | Path,
    force: bool = False,
) -> pd.DataFrame:
    cache_path = CACHE_DIR / f"ndvi_{field_id}.csv"

    if not force:
        cached = load_cached(cache_path, parse_dates=["date"])
        if cached is not None and not cached.empty:
            return cached

    _fail_if_no_credentials()

    api = SentinelAPI(
        os.environ["COPERNICUS_USERNAME"],
        os.environ["COPERNICUS_PASSWORD"],
        os.environ.get(
            "COPERNICUS_API_URL", "https://apihub.copernicus.eu/apihub"
        ),
    )

    footprint = geojson_to_wkt(read_geojson(str(geojson_path)))

    records: list[dict] = []
    for year in range(START_YEAR, END_YEAR + 1):
        start_date = f"{year}0301"
        end_date = f"{year}1130"

        products = api.query(
            footprint,
            date=(start_date, end_date),
            platformname="Sentinel-2",
            producttype="S2MSI2A",
            cloudcoverpercentage=(0, SENTINEL2_CLOUD_MAX),
        )

        df_products = api.to_dataframe(products)
        if df_products.empty:
            continue

        df_products = df_products.sort_values("beginposition")
        for product_id, product_row in df_products.iterrows():
            title = product_row["title"]
            cloud_cover = product_row.get("cloudcoverpercentage", None)
            begin_pos = product_row.get("beginposition", None)

            download = api.download(
                product_id,
                directory_path=str(
                    RUNTIME_BASE / "eda" / "field-dashboard" / "downloads"
                ),
            )
            zip_path = Path(download["path"])

            extract_root = (
                RUNTIME_BASE
                / "eda"
                / "field-dashboard"
                / "extracted"
                / zip_path.stem
            )
            extract_root.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(zip_path) as zf:
                zf.extractall(extract_root)

            safe_dirs = [p for p in extract_root.iterdir() if p.suffix == ".SAFE"]
            if not safe_dirs:
                continue
            safe_dir = safe_dirs[0]

            try:
                stats = _scene_ndvi_stats(safe_dir, field_gdf)
            except Exception:
                continue

            if stats is None:
                continue

            records.append(
                {
                    "date": (
                        pd.to_datetime(begin_pos).isoformat()
                        if begin_pos
                        else None
                    ),
                    "year": year,
                    "cloud_cover": (
                        float(cloud_cover) if cloud_cover is not None else None
                    ),
                    "product_title": title,
                    **stats,
                }
            )

    result = pd.DataFrame(records)
    if not result.empty:
        result["date"] = pd.to_datetime(result["date"])
        result = result.sort_values("date").reset_index(drop=True)

    save_cache(result, cache_path)
    return result
