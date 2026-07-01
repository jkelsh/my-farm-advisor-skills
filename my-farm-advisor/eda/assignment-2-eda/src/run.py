#!/usr/bin/env python3
"""
run.py — Assignment 2 EDA orchestrator.

Runs all three analysis categories (boundaries, CDL, weather) and saves
PNG outputs and CSV comparison tables under OUTPUT_DIR.

Usage:
    export DATA_PIPELINE_DATA_ROOT=~/my-farm-advisor-runtime
    python src/run.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from config import OUTPUT_DIR
from loader import (
    load_boundaries,
    load_cdl_composition,
    load_cdl_rotation,
    load_weather,
    validate_data,
)
from ndvi import load_ndvi_proxy


def main() -> None:
    print("=" * 60)
    print("  Assignment 2 — Cross-Grower Field-Level EDA")
    print("=" * 60)

    print("\nLoading data...")
    boundaries = load_boundaries()
    cdl_comp = load_cdl_composition()
    cdl_rot = load_cdl_rotation()
    weather = load_weather()

    print("\nValidating data...")
    validate_data(boundaries, cdl_comp, weather)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"\nOutputs → {OUTPUT_DIR}\n")

    # ----- Boundaries -----
    print("-" * 40)
    print("  Boundaries")
    print("-" * 40)
    from boundaries import (
        compare_field_sizes,
        plot_area_by_grower,
        plot_area_distribution,
    )
    plot_area_distribution(boundaries)
    plot_area_by_grower(boundaries)
    compare_field_sizes(boundaries)

    # ----- CDL -----
    print("\n" + "-" * 40)
    print("  CDL / Cropland Data Layer")
    print("-" * 40)
    from cdl import (
        compare_rotation_intensity,
        plot_crop_composition,
        plot_crop_diversity,
    )
    plot_crop_composition(cdl_comp)
    plot_crop_diversity(cdl_comp)
    compare_rotation_intensity(cdl_comp, cdl_rot)

    # ----- Weather -----
    print("\n" + "-" * 40)
    print("  Weather")
    print("-" * 40)
    from weather import (
        plot_cross_correlation,
        plot_cumulative_gdd,
        plot_cumulative_precip,
        plot_field_locations,
        plot_gdd_accumulation,
        plot_gdd_vs_yield,
        plot_growing_season_scatter,
        plot_monthly_precip_climatology,
        plot_precip_vs_yield,
    )
    plot_monthly_precip_climatology(weather)
    plot_gdd_accumulation(weather)
    plot_growing_season_scatter(weather)
    plot_cross_correlation(weather)

    print("\n  Loading NDVI yield proxy...")
    ndvi = load_ndvi_proxy()
    print(f"  Loaded {len(ndvi)} field-year NDVI records")
    plot_gdd_vs_yield(weather, ndvi)
    plot_precip_vs_yield(weather, ndvi)

    print("\n  Cumulative line plots...")
    plot_cumulative_precip(weather)
    plot_cumulative_gdd(weather)

    print("\n  Geospatial map...")
    plot_field_locations(boundaries)

    print("\n" + "=" * 60)
    print("  Done — all outputs in", OUTPUT_DIR)
    print("=" * 60)


if __name__ == "__main__":
    main()
