from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import kruskal

from config import GROWERS, GROWER_LABELS, OUTPUT_DIR

import matplotlib
matplotlib.use("Agg")


def _ensure_outputs() -> Path:
    out = OUTPUT_DIR / "boundaries"
    out.mkdir(parents=True, exist_ok=True)
    return out


def plot_area_distribution(data: dict[str, gpd.GeoDataFrame]) -> None:
    out_dir = _ensure_outputs()
    all_areas: list[float] = []
    for g_slug, gdf in data.items():
        projected = gdf.to_crs("EPSG:5070")
        for _, row in gdf.iterrows():
            area_acres = float(row.get("area_acres", 0))
            if area_acres < 0.5:
                idx = row.name
                area_acres = projected.loc[idx].geometry.area / 4046.8564224
            all_areas.append(area_acres)

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(all_areas, bins=12, color="#2c7bb6", edgecolor="white", alpha=0.8)
    ax.set_xlabel("Field Area (acres)")
    ax.set_ylabel("Number of Fields")
    ax.set_title("Field Area Distribution (All Growers)")
    ax.spines[["top", "right"]].set_visible(False)
    mean_area = np.mean(all_areas)
    median_area = np.median(all_areas)
    ax.axvline(mean_area, color="#d7191c", linestyle="--", label=f"Mean: {mean_area:.1f} ac")
    ax.axvline(median_area, color="#fdae61", linestyle=":", label=f"Median: {median_area:.1f} ac")
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(out_dir / "field_area_distribution.png", dpi=150)
    plt.close(fig)
    print(f"  [boundaries] saved field_area_distribution.png")


def plot_area_by_grower(data: dict[str, gpd.GeoDataFrame]) -> None:
    out_dir = _ensure_outputs()
    rows: list[dict] = []
    for g_slug, gdf in data.items():
        projected = gdf.to_crs("EPSG:5070")
        for idx, row in gdf.iterrows():
            area_acres = float(row.get("area_acres", 0))
            if area_acres < 0.5:
                area_acres = projected.loc[idx].geometry.area / 4046.8564224
            rows.append({"grower": GROWER_LABELS[g_slug], "area_acres": area_acres})
    df = pd.DataFrame(rows)

    fig, ax = plt.subplots(figsize=(7, 5))
    groups = [
        df[df["grower"] == g]["area_acres"].values
        for g in ["Nebraska", "Iowa", "Illinois"]
    ]
    bp = ax.boxplot(groups, patch_artist=True)
    ax.set_xticklabels(["Nebraska", "Iowa", "Illinois"])
    colors = ["#d73027", "#4575b4", "#1a9850"]
    for patch, color in zip(bp["boxes"], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.7)
    for i, g in enumerate(["Nebraska", "Iowa", "Illinois"]):
        vals = df[df["grower"] == g]["area_acres"]
        jitter = np.random.default_rng(42).uniform(-0.15, 0.15, len(vals))
        ax.scatter(np.full(len(vals), i + 1) + jitter, vals, color="black", alpha=0.4, s=25, zorder=3)
    ax.set_ylabel("Field Area (acres)")
    ax.set_title("Field Area by Grower")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "field_area_by_grower.png", dpi=150)
    plt.close(fig)
    print(f"  [boundaries] saved field_area_by_grower.png")


def compare_field_sizes(data: dict[str, gpd.GeoDataFrame]) -> None:
    out_dir = _ensure_outputs()
    stats_rows: list[dict] = []
    groups: list[list[float]] = []
    group_labels: list[str] = []
    for g_slug, gdf in data.items():
        projected = gdf.to_crs("EPSG:5070")
        areas: list[float] = []
        for idx, row in gdf.iterrows():
            area_acres = float(row.get("area_acres", 0))
            if area_acres < 0.5:
                area_acres = projected.loc[idx].geometry.area / 4046.8564224
            areas.append(area_acres)
        arr = np.array(areas)
        stats_rows.append({
            "grower": GROWER_LABELS[g_slug],
            "n_fields": len(arr),
            "mean_ac": round(float(np.mean(arr)), 1),
            "median_ac": round(float(np.median(arr)), 1),
            "std_ac": round(float(np.std(arr, ddof=1)), 1),
            "cv_pct": round(float(np.std(arr, ddof=1) / np.mean(arr) * 100), 1),
            "min_ac": round(float(np.min(arr)), 1),
            "max_ac": round(float(np.max(arr)), 1),
        })
        groups.append(areas)
        group_labels.append(GROWER_LABELS[g_slug])

    stats_df = pd.DataFrame(stats_rows)

    if len(groups) >= 2:
        h_stat, p_val = kruskal(*groups)
        stats_df["kruskal_h"] = round(h_stat, 2)
        stats_df["kruskal_p"] = f"{p_val:.4f}"
        stats_df["significant"] = p_val < 0.05

    stats_df.to_csv(out_dir / "field_area_stats.csv", index=False)
    print(f"  [boundaries] saved field_area_stats.csv")
