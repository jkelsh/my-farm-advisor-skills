#!/usr/bin/env python3
"""
run.py — Field Dashboard orchestrator.

Generates self-contained Bokeh HTML dashboards per field with NDVI,
Precipitation, Temperature, and GDD time-series panels.

Usage:
    export DATA_PIPELINE_DATA_ROOT=~/my-farm-advisor-runtime
    export COPERNICUS_USERNAME=your_user
    export COPERNICUS_PASSWORD=your_pass

    # Single field
    python src/run.py --grower-slug ne-grower --farm-slug ne-grower-nebraska --field-id field_1

    # Multiple fields
    python src/run.py --grower-slug ne-grower --farm-slug ne-grower-nebraska --field-ids field_1 field_2

    # All fields in a farm
    python src/run.py --grower-slug ne-grower --farm-slug ne-grower-nebraska

    # With explicit state FIPS (overrides grower lookup)
    python src/run.py --grower-slug ne-grower --farm-slug ne-grower-nebraska --state-fips 31
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import geopandas as gpd
import pandas as pd

from config import (
    CACHE_DIR,
    END_YEAR,
    GROWER_LABELS,
    GROWER_STATE_FIPS,
    OUTPUT_DIR,
    RUNTIME_BASE,
    START_YEAR,
)


def _field_output_path(field_id: str, grower_slug: str, farm_slug: str) -> Path:
    return (
        RUNTIME_BASE / "growers" / grower_slug / "farms" / farm_slug
        / "fields" / field_id / "derived" / "reports"
        / f"{field_id}_dashboard.html"
    )


def _field_boundary_path(field_dir: Path) -> Path | None:
    candidates = [
        field_dir / "boundaries.geojson",
        field_dir / "boundary" / "field_boundary.geojson",
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


def _resolve_fields(
    grower_slug: str, farm_slug: str,
    field_ids: list[str] | None,
) -> dict[str, gpd.GeoDataFrame]:
    fields_dir = RUNTIME_BASE / "growers" / grower_slug / "farms" / farm_slug / "fields"

    if not fields_dir.exists():
        raise FileNotFoundError(
            f"Fields directory not found: {fields_dir}\n"
            f"Run data-pipeline install/seeding first."
        )

    if field_ids:
        selected: dict[str, gpd.GeoDataFrame] = {}
        for fid in field_ids:
            boundary_path = _field_boundary_path(fields_dir / fid)
            if boundary_path is None:
                raise FileNotFoundError(
                    f"Boundary not found for field '{fid}' "
                    f"(checked boundaries.geojson and boundary/field_boundary.geojson)"
                )
            gdf = gpd.read_file(boundary_path)
            if gdf.empty:
                raise ValueError(f"Empty boundary GeoJSON for field '{fid}'")
            selected[fid] = gdf
        return selected

    result: dict[str, gpd.GeoDataFrame] = {}
    for field_dir in sorted(fields_dir.iterdir()):
        if not field_dir.is_dir():
            continue
        boundary_path = _field_boundary_path(field_dir)
        if boundary_path is None:
            continue
        gdf = gpd.read_file(boundary_path)
        if gdf.empty:
            continue
        result[field_dir.name] = gdf

    if not result:
        raise FileNotFoundError(
            f"No field boundaries found under {fields_dir}"
        )
    return result


def _make_geojson_union(
    fields: dict[str, gpd.GeoDataFrame]
) -> str:
    from shapely.geometry import mapping

    gdfs = list(fields.values())
    if len(gdfs) == 1:
        geom = gdfs[0].geometry.union_all()
    else:
        geom = gpd.GeoDataFrame(pd.concat(gdfs, ignore_index=True)).geometry.union_all()

    union_gdf = gpd.GeoDataFrame(geometry=[geom], crs=gdfs[0].crs)
    collection = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {},
                "geometry": mapping(union_gdf.geometry.iloc[0]),
            }
        ],
    }

    import json
    result = OUTPUT_DIR / "cache" / "_aoi_union.geojson"
    result.parent.mkdir(parents=True, exist_ok=True)
    with open(result, "w") as f:
        json.dump(collection, f)
    return str(result)


def _run_for_field(
    field_id: str,
    field_gdf: gpd.GeoDataFrame,
    geojson_union_path: str,
    state_fips: str,
    crop: str,
    force: bool,
    grower_slug: str,
    farm_slug: str,
) -> None:
    from pipeline_ndvi import load_pipeline_ndvi
    from sentinel_ndvi import fetch_ndvi_time_series
    from load_weather import fetch_weather
    from load_cdl import fetch_cdl_history
    from events import detect_all_events
    from dashboard import build_dashboard

    label = field_id
    print(f"\n{'=' * 50}")
    print(f"  Processing: {label}")
    print(f"{'=' * 50}")

    ndvi_df = load_pipeline_ndvi(field_id, grower_slug, farm_slug, force=force)
    if ndvi_df.empty:
        ndvi_df = fetch_ndvi_time_series(
            field_id, field_gdf, geojson_union_path, force=force
        )
    print(f"  [ndvi] {len(ndvi_df)} scenes loaded")

    weather_df = fetch_weather(
        field_id, field_gdf, force=force,
        grower_slug=grower_slug, farm_slug=farm_slug,
    )
    weather_df["year"] = weather_df["date"].dt.year
    print(f"  [weather] {len(weather_df)} days loaded")

    cdl_df = fetch_cdl_history(field_id, field_gdf, state_fips, force=force)
    print(f"  [cdl] {len(cdl_df)} years loaded")

    print(f"  [events] Detecting notable events...")
    detected = detect_all_events(ndvi_df, weather_df, cdl_df, crop=crop)
    for evt_type, evt_df in detected.items():
        if not evt_df.empty:
            print(f"    {evt_type}: {len(evt_df)} event(s)")

    output_path = str(_field_output_path(field_id, grower_slug, farm_slug))
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    build_dashboard(
        field_id, ndvi_df, weather_df, cdl_df,
        detected, output_path=output_path, crop=crop,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate per-field Bokeh HTML dashboards"
    )
    parser.add_argument(
        "--grower-slug", required=True,
        help="Grower slug (e.g., ne-grower, ia-grower, il-grower)",
    )
    parser.add_argument(
        "--farm-slug", required=True,
        help="Farm slug (e.g., ne-grower-nebraska)",
    )
    parser.add_argument(
        "--field-id",
        help="Single field ID (e.g., field_1)",
    )
    parser.add_argument(
        "--field-ids", nargs="+",
        help="One or more field IDs",
    )
    parser.add_argument(
        "--state-fips",
        help="State FIPS code (e.g., 31). Derived from grower slug by default.",
    )
    parser.add_argument(
        "--crop", default="corn",
        choices=["corn", "soybeans"],
        help="Crop type for GDD milestones (default: corn)",
    )
    parser.add_argument(
        "--force", action="store_true",
        help="Force regenerate cached NDVI, weather, CDL",
    )

    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    grower_label = GROWER_LABELS.get(args.grower_slug, args.grower_slug)
    print(f"Grower: {grower_label}")
    print(f"Farm: {args.farm_slug}")
    print(f"Season: {START_YEAR}–{END_YEAR}")
    print(f"Crop: {args.crop}")

    state_fips = args.state_fips or GROWER_STATE_FIPS.get(args.grower_slug)
    if not state_fips:
        raise SystemExit(
            f"ERROR: Unknown state FIPS for grower '{args.grower_slug}'. "
            f"Provide --state-fips."
        )

    field_ids = None
    if args.field_id:
        field_ids = [args.field_id]
    elif args.field_ids:
        field_ids = list(args.field_ids)

    print(f"\nResolving fields...")
    fields = _resolve_fields(args.grower_slug, args.farm_slug, field_ids)
    print(f"  Found {len(fields)} field(s): {', '.join(fields.keys())}")

    print(f"\nBuilding union AOI for Sentinel-2 search...")
    geojson_union = _make_geojson_union(fields)
    print(f"  AOI union saved to {geojson_union}")

    for field_id, field_gdf in fields.items():
        _run_for_field(
            field_id, field_gdf, geojson_union,
            state_fips, args.crop, args.force,
            args.grower_slug, args.farm_slug,
        )

    print(f"\n{'=' * 50}")
    print(f"  All dashboards saved")
    print(f"{'=' * 50}")


if __name__ == "__main__":
    main()
