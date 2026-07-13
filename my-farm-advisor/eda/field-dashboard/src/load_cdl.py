from __future__ import annotations

from collections import Counter
from pathlib import Path

import geopandas as gpd
import pandas as pd
import rasterio
from rasterio.mask import mask
import requests

from cache import load_cached, save_cache
from config import CACHE_DIR, RUNTIME_BASE, START_YEAR, END_YEAR


_CROP_NAMES: dict[int, str] = {
    0: "Background",
    1: "Corn",
    4: "Sorghum",
    5: "Soybeans",
    6: "Sunflower",
    21: "Barley",
    22: "Durum Wheat",
    23: "Spring Wheat",
    24: "Winter Wheat",
    25: "Other Small Grains",
    26: "Dbl Crop WinWht/Soybeans",
    27: "Rye",
    28: "Oats",
    29: "Millet",
    30: "Speltz",
    31: "Canola",
    32: "Flaxseed",
    33: "Safflower",
    34: "Rape Seed",
    35: "Mustard",
    36: "Alfalfa",
    37: "Other Hay",
    38: "Camelina",
    39: "Buckwheat",
    41: "Sugarbeets",
    42: "Dry Beans",
    43: "Potatoes",
    44: "Other Crops",
    45: "Sweet Potatoes",
    46: "Misc Vegs & Fruits",
    47: "Watermelons",
    48: "Onions",
    49: "Cucumbers",
    50: "Chick Peas",
    51: "Lentils",
    52: "Peas",
    53: "Tomatoes",
    54: "Clover/Wildflowers",
    55: "Sod/Grass Seed",
    56: "Fallow/Idle Cropland",
    57: "Garlic",
    58: "Cherries",
    59: "Apples",
    60: "Grapes",
    61: "Fallow/Idle",
    66: "Pears",
    67: "Cranberries",
    68: "Nectarines",
    69: "Peaches",
    70: "Plums",
    71: "Strawberries",
    72: "Triticale",
    74: "Raspberries",
    75: "Blueberries",
    76: "Peppers",
    77: "Pumpkins",
    81: "Lettuce",
    82: "Celery",
    83: "Asparagus",
    87: "Tree Nuts",
    88: "Cantaloupes",
    92: "Honeydew Melons",
    111: "Switchgrass",
    131: "Peanuts",
    141: "Deciduous Forest",
    142: "Evergreen Forest",
    143: "Mixed Forest",
    152: "Shrubland",
    176: "Grassland/Pasture",
    190: "Developed/High Intensity",
    195: "Developed/Medium Intensity",
    198: "Developed/Low Intensity",
    199: "Developed/Open",
}


def _shared_cdl_path(year: int, state_fips: str) -> Path:
    return (
        RUNTIME_BASE
        / "shared"
        / "cdl"
        / "rasters"
        / f"CDL_{year}_{state_fips}.tif"
    )


def _download_cdl_raster(year: int, state_fips: str) -> Path:
    url = (
        f"https://nassgeodata.gmu.edu/nass_data_cache/byfips"
        f"/CDL_{year}_{state_fips}.tif"
    )
    dest = _shared_cdl_path(year, state_fips)
    dest.parent.mkdir(parents=True, exist_ok=True)

    if dest.exists():
        return dest

    print(f"  [cdl] Downloading CDL {year} for FIPS {state_fips}...")
    resp = requests.get(url, stream=True, timeout=600)
    resp.raise_for_status()
    with open(dest, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8 * 1024 * 1024):
            f.write(chunk)
    print(f"  [cdl] Saved {dest}")
    return dest


def fetch_cdl_history(
    field_id: str,
    field_gdf: gpd.GeoDataFrame,
    state_fips: str,
    force: bool = False,
) -> pd.DataFrame:
    cache_path = CACHE_DIR / f"cdl_{field_id}.csv"

    if not force:
        cached = load_cached(cache_path)
        if cached is not None and not cached.empty:
            return cached

    records: list[dict] = []

    for year in range(START_YEAR, END_YEAR + 1):
        raster_path = _shared_cdl_path(year, state_fips)

        if not raster_path.exists():
            try:
                raster_path = _download_cdl_raster(year, state_fips)
            except Exception as e:
                print(f"  [cdl] Warning: could not fetch CDL {year}: {e}")
                continue

        try:
            with rasterio.open(raster_path) as src:
                field_proj = field_gdf.to_crs(src.crs)
                geom = [field_proj.geometry.iloc[0].__geo_interface__]
                out_image, _ = mask(src, geom, crop=True)
                pixels = out_image[0]
                valid = pixels[pixels > 0]

                if valid.size > 0:
                    counts = Counter(valid.flat)
                    total = len(valid)
                    top3 = counts.most_common(3)
                    dominant_code = top3[0][0]
                    dominant_pct = top3[0][1] / total * 100
                    comp_parts = []
                    for code, cnt in top3:
                        name = _CROP_NAMES.get(int(code), f"Code_{code}")
                        pct = round(cnt / total * 100, 1)
                        comp_parts.append(f"{name}:{pct}%")
                    composition = ", ".join(comp_parts)
                else:
                    dominant_code = 0
                    dominant_pct = 0.0
                    composition = "No data"

                records.append(
                    {
                        "year": year,
                        "crop_code": int(dominant_code),
                        "crop_name": _CROP_NAMES.get(
                            int(dominant_code), f"Code_{dominant_code}"
                        ),
                        "dominant_pct": round(dominant_pct, 1),
                        "pixel_count": int(valid.size),
                        "composition": composition,
                    }
                )
        except Exception as e:
            print(f"  [cdl] Warning: could not process CDL {year}: {e}")
            continue

    result = pd.DataFrame(records)
    save_cache(result, cache_path)
    return result
