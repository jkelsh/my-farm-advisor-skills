from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import kruskal

from config import GROWERS, GROWER_LABELS, OUTPUT_DIR

import matplotlib
matplotlib.use("Agg")


def _ensure_outputs() -> Path:
    out = OUTPUT_DIR / "cdl"
    out.mkdir(parents=True, exist_ok=True)
    return out


def _load_crop_palette() -> dict[str, str]:
    return {
        "Corn": "#2E7D32",
        "Soybeans": "#F9A825",
        "Wheat": "#E65100",
        "Cotton": "#1565C0",
        "Rice": "#00ACC1",
        "Grass/Pasture": "#A5D6A7",
        "Alfalfa": "#66BB6A",
        "Fallow/Idle Cropland": "#BCAAA4",
        "Other Hay/Non Alfalfa": "#8D6E63",
        "Developed": "#9E9E9E",
        "Woody Wetlands": "#4DB6AC",
        "Herbaceous Wetlands": "#80CBC4",
        "Open Water": "#42A5F5",
        "Shrubland": "#A1887F",
        "Deciduous Forest": "#66BB6A",
    }


def plot_crop_composition(data: dict[str, pd.DataFrame]) -> None:
    out_dir = _ensure_outputs()
    palette = _load_crop_palette()

    fig, axes = plt.subplots(1, 3, figsize=(14, 5), sharex=False)
    for ax, (g_slug, _) in zip(axes, GROWERS):
        label = GROWER_LABELS[g_slug]
        cdf = data[g_slug]
        agg = (
            cdf.groupby("crop_name")["pct"]
            .mean()
            .sort_values(ascending=True)
        )
        colors = [palette.get(c, "#999999") for c in agg.index]
        ax.barh(agg.index, agg.values, color=colors, edgecolor="white", height=0.7)
        ax.set_xlabel("Mean % of Field")
        ax.set_title(label, fontweight="bold")
        ax.spines[["top", "right"]].set_visible(False)
        for tick in ax.get_yticklabels():
            tick.set_fontsize(8)

    fig.suptitle("Crop Composition by Grower (2021–2025 Average)", fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(out_dir / "crop_composition_by_grower.png", dpi=150)
    plt.close(fig)
    print(f"  [cdl] saved crop_composition_by_grower.png")


def _shannon_index(series: pd.Series) -> float:
    counts = series.value_counts()
    total = counts.sum()
    props = counts / total
    return -float(np.sum(props * np.log2(props + 1e-10)))


def plot_crop_diversity(data: dict[str, pd.DataFrame]) -> None:
    out_dir = _ensure_outputs()
    rows: list[dict] = []
    for g_slug, _ in GROWERS:
        label = GROWER_LABELS[g_slug]
        cdf = data[g_slug]
        for field_id, fdf in cdf.groupby("field_id"):
            shannon = _shannon_index(fdf["crop_name"])
            rows.append({"grower": label, "field_id": field_id, "shannon_h": shannon})
    div_df = pd.DataFrame(rows)

    fig, ax = plt.subplots(figsize=(8, 5))
    positions = []
    labels_local = []
    for i, (g_name, color) in enumerate(
        zip(["Nebraska", "Iowa", "Illinois"], ["#d73027", "#4575b4", "#1a9850"])
    ):
        vals = div_df[div_df["grower"] == g_name]["shannon_h"].values
        if len(vals) == 0:
            continue
        pos = np.full(len(vals), i + 1)
        jitter = np.random.default_rng(i).uniform(-0.2, 0.2, len(vals))
        ax.scatter(pos + jitter, vals, color=color, alpha=0.7, s=40, zorder=3)
        positions.append(i + 1)
        labels_local.append(g_name)
        median = np.median(vals)
        ax.plot([i + 0.7, i + 1.3], [median, median], color="black", linewidth=2, zorder=4)

    ax.set_xticks(positions)
    ax.set_xticklabels(labels_local)
    ax.set_ylabel("Shannon Diversity Index (H')")
    ax.set_title("Crop Diversity by Field")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "crop_diversity_by_field.png", dpi=150)
    plt.close(fig)
    print(f"  [cdl] saved crop_diversity_by_field.png")


def _dominant_pattern(crop_sequence: list[str]) -> str:
    if len(crop_sequence) < 2:
        return crop_sequence[0] if crop_sequence else "unknown"
    if all(c in ("Corn", "Soybeans") for c in crop_sequence):
        return "Corn-Soybean"
    unique = set(crop_sequence)
    if len(unique) >= 3:
        return "Diverse"
    return "/".join(sorted(unique))


def compare_rotation_intensity(
    composition: dict[str, pd.DataFrame],
    rotation: dict[str, pd.DataFrame],
) -> None:
    out_dir = _ensure_outputs()
    rows: list[dict] = []
    for g_slug, _ in GROWERS:
        label = GROWER_LABELS[g_slug]
        cdf = composition[g_slug]
        fields = cdf["field_id"].unique()
        for field_id in fields:
            fdf = cdf[cdf["field_id"] == field_id].copy()
            n_years = fdf["year"].nunique()
            top_crops = (
                fdf.loc[fdf.groupby("year")["pct"].idxmax()]["crop_name"].tolist()
            )
            corn_soy = sum(
                1 for c in top_crops if c in ("Corn", "Soybeans")
            )
            diversity = _shannon_index(fdf["crop_name"])
            rows.append({
                "grower": label,
                "field_id": field_id,
                "n_years": n_years,
                "corn_soybean_years": corn_soy,
                "cs_ratio": round(corn_soy / max(n_years, 1), 2),
                "shannon_h": round(diversity, 3),
                "dominant_pattern": _dominant_pattern(top_crops),
            })

    rot_df = pd.DataFrame(rows)
    rot_df.to_csv(out_dir / "rotation_intensity.csv", index=False)
    print(f"  [cdl] saved rotation_intensity.csv")

    fig, ax = plt.subplots(figsize=(8, 5))
    positions = []
    labels_local = []
    for i, (g_name, color) in enumerate(
        zip(["Nebraska", "Iowa", "Illinois"], ["#d73027", "#4575b4", "#1a9850"])
    ):
        vals = rot_df[rot_df["grower"] == g_name]["cs_ratio"].values
        if len(vals) == 0:
            continue
        pos = np.full(len(vals), i + 1)
        jitter = np.random.default_rng(i + 10).uniform(-0.2, 0.2, len(vals))
        ax.scatter(pos + jitter, vals, color=color, alpha=0.7, s=40, zorder=3)
        positions.append(i + 1)
        labels_local.append(g_name)
        median_cs = np.median(vals)
        ax.plot([i + 0.7, i + 1.3], [median_cs, median_cs], color="black", linewidth=2, zorder=4)

    ax.set_xticks(positions)
    ax.set_xticklabels(labels_local)
    ax.set_ylabel("Corn/Soybean Ratio (proportion of years)")
    ax.set_title("Rotation Intensity: Corn/Soybean vs. Diverse Rotations")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_ylim(-0.05, 1.05)
    fig.tight_layout()
    fig.savefig(out_dir / "rotation_intensity.png", dpi=150)
    plt.close(fig)
    print(f"  [cdl] saved rotation_intensity.png")

    groups = [
        rot_df[rot_df["grower"] == g_name]["cs_ratio"].values
        for g_name in ["Nebraska", "Iowa", "Illinois"]
    ]
    groups = [g for g in groups if len(g) > 0]
    if len(groups) >= 2:
        h_stat, p_val = kruskal(*groups)
        with open(out_dir / "rotation_kruskal.txt", "w") as f:
            f.write(f"Kruskal-Wallis H: {h_stat:.3f}\n")
            f.write(f"p-value: {p_val:.4f}\n")
            f.write(f"Significant (p<0.05): {p_val < 0.05}\n")
        print(f"  [cdl] saved rotation_kruskal.txt")
