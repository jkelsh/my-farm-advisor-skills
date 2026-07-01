from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import GDD_BASE_TEMP, GROWERS, GROWER_LABELS, OUTPUT_DIR, RUNTIME_BASE, WEATHER_YEARS

import matplotlib
matplotlib.use("Agg")


def _ensure_outputs() -> Path:
    out = OUTPUT_DIR / "weather"
    out.mkdir(parents=True, exist_ok=True)
    return out


_GROWING_DOY_START = 91
_GROWING_DOY_END = 304


def _gdd(tmax: float, tmin: float, base: float = GDD_BASE_TEMP) -> float:
    avg = (tmax + tmin) / 2.0
    return max(0.0, avg - base)


def plot_monthly_precip_climatology(data: dict[str, pd.DataFrame]) -> None:
    out_dir = _ensure_outputs()
    month_labels = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

    fig, ax = plt.subplots(figsize=(10, 5))
    width = 0.25
    x = np.arange(12)
    grower_order = ["Nebraska", "Iowa", "Illinois"]
    color_map = {"Nebraska": "#d73027", "Iowa": "#4575b4", "Illinois": "#1a9850"}
    slug_map = {v: k for k, v in GROWER_LABELS.items()}

    for i, g_name in enumerate(grower_order):
        g_slug = slug_map[g_name]
        wdf = data[g_slug].copy()
        wdf["month"] = wdf["date"].dt.month
        monthly = wdf.groupby("month")["PRECTOTCORR"].agg(["mean", "std"])
        offset = (i - 1) * width
        ax.bar(
            x + offset, monthly["mean"].values, width,
            yerr=monthly["std"].values,
            label=g_name, color=color_map[g_name], alpha=0.8,
            capsize=3, error_kw={"linewidth": 1},
        )

    ax.set_xticks(x)
    ax.set_xticklabels(month_labels)
    ax.set_ylabel("Precipitation (mm/day)")
    ax.set_title("Monthly Precipitation Climatology (2021–2025)")
    ax.legend(fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "monthly_precip_climatology.png", dpi=150)
    plt.close(fig)
    print(f"  [weather] saved monthly_precip_climatology.png")


def plot_gdd_accumulation(data: dict[str, pd.DataFrame]) -> None:
    out_dir = _ensure_outputs()

    fig, axes = plt.subplots(1, 3, figsize=(14, 5), sharey=True)
    colors_year = {2021: "#1f78b4", 2022: "#33a02c", 2023: "#e31a1c",
                   2024: "#ff7f00", 2025: "#6a3d9a"}

    for ax, (g_slug, _) in zip(axes, GROWERS):
        label = GROWER_LABELS[g_slug]
        wdf = data[g_slug].copy()
        wdf["doy"] = wdf["date"].dt.dayofyear
        wdf["gdd"] = wdf.apply(
            lambda r: _gdd(r["T2M_MAX"], r["T2M_MIN"]), axis=1
        )

        for year in WEATHER_YEARS:
            ydf = wdf[wdf["date"].dt.year == year].copy()
            if ydf.empty:
                continue
            ydf = ydf.sort_values("doy")
            ydf["cum_gdd"] = ydf["gdd"].cumsum()
            ax.plot(
                ydf["doy"], ydf["cum_gdd"],
                color=colors_year[year], alpha=0.8,
                label=str(year) if ax == axes[0] else "",
                linewidth=1.5,
            )

        ax.set_title(label, fontweight="bold")
        ax.set_xlabel("Day of Year")
        if ax == axes[0]:
            ax.set_ylabel("Cumulative GDD (base 10°C)")
        ax.spines[["top", "right"]].set_visible(False)

    axes[0].legend(fontsize=8, loc="upper left")
    fig.suptitle("GDD Accumulation by Year", fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(out_dir / "gdd_accumulation.png", dpi=150)
    plt.close(fig)
    print(f"  [weather] saved gdd_accumulation.png")


def plot_growing_season_scatter(data: dict[str, pd.DataFrame]) -> None:
    out_dir = _ensure_outputs()

    rows: list[dict] = []
    for g_slug, _ in GROWERS:
        label = GROWER_LABELS[g_slug]
        wdf = data[g_slug].copy()
        wdf["doy"] = wdf["date"].dt.dayofyear
        wdf["gdd"] = wdf.apply(
            lambda r: _gdd(r["T2M_MAX"], r["T2M_MIN"]), axis=1
        )
        season = wdf[(wdf["doy"] >= _GROWING_DOY_START) & (wdf["doy"] <= _GROWING_DOY_END)]

        for field_id, fdf in season.groupby("field_id"):
            for year, ydf in fdf.groupby(fdf["date"].dt.year):
                total_gdd = ydf["gdd"].sum()
                total_precip = ydf["PRECTOTCORR"].sum()
                rows.append({
                    "grower": label,
                    "field_id": field_id,
                    "year": year,
                    "gdd": round(total_gdd, 1),
                    "precip_mm": round(total_precip, 1),
                })

    sc_df = pd.DataFrame(rows)
    sc_df.to_csv(out_dir / "growing_season_comparison.csv", index=False)
    print(f"  [weather] saved growing_season_comparison.csv")

    fig, ax = plt.subplots(figsize=(8, 6))
    colors = {"Nebraska": "#d73027", "Iowa": "#4575b4", "Illinois": "#1a9850"}
    for g_name, color in colors.items():
        sub = sc_df[sc_df["grower"] == g_name]
        ax.scatter(
            sub["precip_mm"], sub["gdd"],
            c=color, label=g_name, alpha=0.6, s=30, edgecolors="black", linewidth=0.3,
        )

    ax.set_xlabel("Growing Season Precipitation (mm)")
    ax.set_ylabel("Growing Season GDD (base 10°C)")
    ax.set_title("Growing Season Climate Envelope (Apr–Oct, 2021–2025)")
    ax.legend(fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "growing_season_comparison.png", dpi=150)
    plt.close(fig)
    print(f"  [weather] saved growing_season_comparison.png")


def plot_cross_correlation(data: dict[str, pd.DataFrame]) -> None:
    out_dir = _ensure_outputs()

    monthly_stats: dict[str, pd.DataFrame] = {}
    for g_slug, _ in GROWERS:
        label = GROWER_LABELS[g_slug]
        wdf = data[g_slug].copy()
        wdf["year_month"] = wdf["date"].dt.to_period("M").astype(str)
        monthly = wdf.groupby("year_month").agg(
            t2m_mean=("T2M", "mean"),
            precip_sum=("PRECTOTCORR", "sum"),
        ).reset_index()
        monthly["grower"] = label
        monthly_stats[label] = monthly

    merge_df = monthly_stats["Nebraska"][["year_month", "t2m_mean", "precip_sum"]].rename(
        columns={"t2m_mean": "ne_t2m", "precip_sum": "ne_precip"}
    )
    for label in ["Iowa", "Illinois"]:
        merge_df = merge_df.merge(
            monthly_stats[label][["year_month", "t2m_mean", "precip_sum"]].rename(
                columns={"t2m_mean": f"{label.lower()}_t2m",
                         "precip_sum": f"{label.lower()}_precip"}
            ),
            on="year_month",
        )

    corr = merge_df.select_dtypes(include="number").corr()
    corr.to_csv(out_dir / "cross_correlation.csv")
    print(f"  [weather] saved cross_correlation.csv")

    fig, ax = plt.subplots(figsize=(7, 6))
    im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
    labels_list = [
        "NE T2M", "NE Precip",
        "IA T2M", "IA Precip",
        "IL T2M", "IL Precip",
    ]
    ax.set_xticks(range(len(labels_list)))
    ax.set_yticks(range(len(labels_list)))
    ax.set_xticklabels(labels_list, rotation=45, ha="right", fontsize=8)
    ax.set_yticklabels(labels_list, fontsize=8)
    for i in range(len(labels_list)):
        for j in range(len(labels_list)):
            val = corr.values[i, j]
            color = "white" if abs(val) > 0.5 else "black"
            ax.text(j, i, f"{val:.2f}", ha="center", va="center",
                    fontsize=7, color=color)
    fig.colorbar(im, ax=ax, shrink=0.8, label="Pearson r")
    ax.set_title("Monthly Weather Cross-Correlation Across Growers")
    fig.tight_layout()
    fig.savefig(out_dir / "cross_correlation.png", dpi=150)
    plt.close(fig)
    print(f"  [weather] saved cross_correlation.png")


# ── New analyses: yield proxy (peak NDVI) vs GDD / precipitation ──

_CROP_MARKERS: dict[str, str] = {"Corn": "o", "Soybeans": "^"}
_STATE_COLORS: dict[str, str] = {
    "Nebraska": "#d73027", "Iowa": "#4575b4", "Illinois": "#1a9850",
}


def _growing_season_weather(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows: list[dict] = []
    for g_slug, _ in GROWERS:
        label = GROWER_LABELS[g_slug]
        wdf = data[g_slug].copy()
        wdf["doy"] = wdf["date"].dt.dayofyear
        wdf["gdd"] = wdf.apply(lambda r: _gdd(r["T2M_MAX"], r["T2M_MIN"]), axis=1)
        season = wdf[(wdf["doy"] >= _GROWING_DOY_START) & (wdf["doy"] <= _GROWING_DOY_END)]
        for field_id, fdf in season.groupby("field_id"):
            for year, ydf in fdf.groupby(fdf["date"].dt.year):
                rows.append({
                    "grower": label,
                    "field_id": field_id,
                    "year": year,
                    "gdd": round(ydf["gdd"].sum(), 1),
                    "precip_mm": round(ydf["PRECTOTCORR"].sum(), 1),
                })
    return pd.DataFrame(rows)


def _merge_with_yield(weather_df: pd.DataFrame, ndvi_df: pd.DataFrame) -> pd.DataFrame:
    return weather_df.merge(ndvi_df, on=["grower", "field_id", "year"], how="inner")


def _add_regression(ax, x, y, color, label, y_offset: int) -> None:
    from scipy import stats as _stats
    mask = ~(np.isnan(x) | np.isnan(y))
    xv, yv = x[mask], y[mask]
    if len(xv) < 3:
        return
    slope, intercept, r_value, p_value, std_err = _stats.linregress(xv, yv)
    x_line = np.linspace(xv.min(), xv.max(), 100)
    ax.plot(x_line, slope * x_line + intercept, color=color, linewidth=1.5, linestyle="--")
    ax.text(
        0.98, 0.95 - 0.05 * y_offset,
        f"{label}: r={r_value:.3f}{'*' if p_value < 0.05 else ''}",
        transform=ax.transAxes, ha="right", va="top",
        fontsize=8, color=color,
    )


def plot_gdd_vs_yield(data: dict[str, pd.DataFrame], ndvi_df: pd.DataFrame) -> None:
    out_dir = _ensure_outputs()
    gs_weather = _growing_season_weather(data)
    merged = _merge_with_yield(gs_weather, ndvi_df)
    merged.to_csv(out_dir / "gdd_precip_vs_yield.csv", index=False)

    fig, ax = plt.subplots(figsize=(8, 6))
    for g_name in ["Nebraska", "Iowa", "Illinois"]:
        sub = merged[merged["grower"] == g_name]
        for crop, marker in _CROP_MARKERS.items():
            csub = sub[sub["crop_name"] == crop]
            if not csub.empty:
                ax.scatter(
                    csub["gdd"], csub["mean_ndvi"],
                    c=_STATE_COLORS[g_name], marker=marker,
                    alpha=0.7, s=40, edgecolors="black", linewidth=0.3,
                )
        other = sub[~sub["crop_name"].isin(_CROP_MARKERS)]
        if not other.empty:
            ax.scatter(
                other["gdd"], other["mean_ndvi"],
                c=_STATE_COLORS[g_name], marker="s",
                alpha=0.7, s=40, edgecolors="black", linewidth=0.3,
            )

    for i, g_name in enumerate(["Nebraska", "Iowa", "Illinois"]):
        sub = merged[merged["grower"] == g_name]
        if not sub.empty:
            _add_regression(ax, sub["gdd"].values, sub["mean_ndvi"].values,
                            _STATE_COLORS[g_name], g_name, i)

    for g_name in ["Nebraska", "Iowa", "Illinois"]:
        ax.scatter([], [], c=_STATE_COLORS[g_name], marker="o", label=g_name, s=40)
    ax.scatter([], [], c="gray", marker="o", label="Corn", s=40, alpha=0.5)
    ax.scatter([], [], c="gray", marker="^", label="Soybeans", s=40, alpha=0.5)
    ax.scatter([], [], c="gray", marker="s", label="Other", s=40, alpha=0.5)

    ax.set_xlabel("Growing Season GDD (base 10°C)")
    ax.set_ylabel("Peak NDVI (yield proxy)")
    ax.set_title("GDD vs. Peak NDVI by State and Crop (2021–2025)")
    ax.legend(fontsize=7, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "gdd_vs_yield.png", dpi=150)
    plt.close(fig)
    print(f"  [weather] saved gdd_vs_yield.png")


def plot_precip_vs_yield(data: dict[str, pd.DataFrame], ndvi_df: pd.DataFrame) -> None:
    out_dir = _ensure_outputs()
    gs_weather = _growing_season_weather(data)
    merged = _merge_with_yield(gs_weather, ndvi_df)

    fig, ax = plt.subplots(figsize=(8, 6))
    for g_name in ["Nebraska", "Iowa", "Illinois"]:
        sub = merged[merged["grower"] == g_name]
        for crop, marker in _CROP_MARKERS.items():
            csub = sub[sub["crop_name"] == crop]
            if not csub.empty:
                ax.scatter(
                    csub["precip_mm"], csub["mean_ndvi"],
                    c=_STATE_COLORS[g_name], marker=marker,
                    alpha=0.7, s=40, edgecolors="black", linewidth=0.3,
                )
        other = sub[~sub["crop_name"].isin(_CROP_MARKERS)]
        if not other.empty:
            ax.scatter(
                other["precip_mm"], other["mean_ndvi"],
                c=_STATE_COLORS[g_name], marker="s",
                alpha=0.7, s=40, edgecolors="black", linewidth=0.3,
            )

    for i, g_name in enumerate(["Nebraska", "Iowa", "Illinois"]):
        sub = merged[merged["grower"] == g_name]
        if not sub.empty:
            _add_regression(ax, sub["precip_mm"].values, sub["mean_ndvi"].values,
                            _STATE_COLORS[g_name], g_name, i)

    for g_name in ["Nebraska", "Iowa", "Illinois"]:
        ax.scatter([], [], c=_STATE_COLORS[g_name], marker="o", label=g_name, s=40)
    ax.scatter([], [], c="gray", marker="o", label="Corn", s=40, alpha=0.5)
    ax.scatter([], [], c="gray", marker="^", label="Soybeans", s=40, alpha=0.5)
    ax.scatter([], [], c="gray", marker="s", label="Other", s=40, alpha=0.5)

    ax.set_xlabel("Growing Season Precipitation (mm)")
    ax.set_ylabel("Peak NDVI (yield proxy)")
    ax.set_title("Growing Season Rainfall vs. Peak NDVI by State (2021–2025)")
    ax.legend(fontsize=7, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "precip_vs_yield.png", dpi=150)
    plt.close(fig)
    print(f"  [weather] saved precip_vs_yield.png")


def plot_cumulative_precip(data: dict[str, pd.DataFrame]) -> None:
    out_dir = _ensure_outputs()
    fig, axes = plt.subplots(1, 5, figsize=(18, 4), sharey=True)
    grower_order = ["Nebraska", "Iowa", "Illinois"]

    for year_idx, year in enumerate(WEATHER_YEARS):
        ax = axes[year_idx]
        for g_slug, _ in GROWERS:
            label = GROWER_LABELS[g_slug]
            wdf = data[g_slug].copy()
            wdf["doy"] = wdf["date"].dt.dayofyear
            ydf = wdf[wdf["date"].dt.year == year].copy()
            if ydf.empty:
                continue
            for field_id, fdf in ydf.groupby("field_id"):
                fdf = fdf.sort_values("doy")
                fdf["cum_precip"] = fdf["PRECTOTCORR"].cumsum()
                ax.plot(
                    fdf["doy"], fdf["cum_precip"],
                    color=_STATE_COLORS[label], alpha=0.35, linewidth=0.6,
                )
        ax.set_title(str(year), fontweight="bold")
        ax.set_xlabel("Day of Year")
        if year_idx == 0:
            ax.set_ylabel("Cumulative Precip (mm)")
        ax.spines[["top", "right"]].set_visible(False)

    for g_name in grower_order:
        axes[0].plot([], [], color=_STATE_COLORS[g_name], label=g_name, linewidth=2)
    axes[0].legend(fontsize=8, loc="upper left")
    fig.suptitle("Cumulative Precipitation by Field, Year, and State", fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(out_dir / "cumulative_precip.png", dpi=150)
    plt.close(fig)
    print(f"  [weather] saved cumulative_precip.png")


def plot_cumulative_gdd(data: dict[str, pd.DataFrame]) -> None:
    out_dir = _ensure_outputs()
    fig, axes = plt.subplots(1, 5, figsize=(18, 4), sharey=True)
    grower_order = ["Nebraska", "Iowa", "Illinois"]

    for year_idx, year in enumerate(WEATHER_YEARS):
        ax = axes[year_idx]
        for g_slug, _ in GROWERS:
            label = GROWER_LABELS[g_slug]
            wdf = data[g_slug].copy()
            wdf["doy"] = wdf["date"].dt.dayofyear
            wdf["gdd"] = wdf.apply(lambda r: _gdd(r["T2M_MAX"], r["T2M_MIN"]), axis=1)
            ydf = wdf[wdf["date"].dt.year == year].copy()
            if ydf.empty:
                continue
            for field_id, fdf in ydf.groupby("field_id"):
                fdf = fdf.sort_values("doy")
                fdf["cum_gdd"] = fdf["gdd"].cumsum()
                ax.plot(
                    fdf["doy"], fdf["cum_gdd"],
                    color=_STATE_COLORS[label], alpha=0.35, linewidth=0.6,
                )
        ax.set_title(str(year), fontweight="bold")
        ax.set_xlabel("Day of Year")
        if year_idx == 0:
            ax.set_ylabel("Cumulative GDD (base 10°C)")
        ax.spines[["top", "right"]].set_visible(False)

    for g_name in grower_order:
        axes[0].plot([], [], color=_STATE_COLORS[g_name], label=g_name, linewidth=2)
    axes[0].legend(fontsize=8, loc="upper left")
    fig.suptitle("Cumulative GDD by Field, Year, and State", fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(out_dir / "cumulative_gdd.png", dpi=150)
    plt.close(fig)
    print(f"  [weather] saved cumulative_gdd.png")


# ── Geospatial field-locations map ──

def plot_field_locations(boundaries: dict[str, gpd.GeoDataFrame]) -> None:
    from matplotlib.patches import Patch
    import matplotlib.patheffects as path_effects
    from shapely.geometry import box

    out_dir = _ensure_outputs()
    states_path = RUNTIME_BASE / "shared" / "geoadmin" / "l1_states" / "states_usa.geojson"
    counties_path = RUNTIME_BASE / "shared" / "geoadmin" / "l2_counties" / "counties_usa.parquet"

    states = gpd.read_file(states_path)
    target_states = states[states["state_code"].isin(["NE", "IA", "IL"])].copy()
    target_states = target_states.to_crs("EPSG:4326")

    counties = gpd.read_parquet(counties_path)
    county_fips = ["31", "19", "17"]
    target_counties = counties[counties["state_fips"].isin(county_fips)].copy()
    target_counties = target_counties.to_crs("EPSG:4326")

    state_colors = {"ne-grower": "#d73027", "ia-grower": "#4575b4", "il-grower": "#1a9850"}
    state_labels = {"ne-grower": "Nebraska", "ia-grower": "Iowa", "il-grower": "Illinois"}
    marker_styles = {"ne-grower": "o", "ia-grower": "s", "il-grower": "^"}

    fig, ax = plt.subplots(figsize=(10, 7))

    target_counties.plot(ax=ax, facecolor="none", edgecolor="#cccccc", linewidth=0.3, alpha=0.7)
    target_states.plot(ax=ax, facecolor="none", edgecolor="#333333", linewidth=1.5, alpha=0.8)

    all_centroids = []
    for g_slug, bdf in boundaries.items():
        bdf_proj = bdf.to_crs("EPSG:5070")
        centroids = bdf_proj.geometry.centroid.to_crs("EPSG:4326")
        ax.scatter(
            centroids.x, centroids.y,
            marker=marker_styles[g_slug],
            c=state_colors[g_slug],
            edgecolors="black",
            linewidths=0.6,
            s=120,
            alpha=0.9,
            zorder=5,
        )
        all_centroids.append(centroids)

    all_cx = pd.concat(all_centroids)
    margin = 0.5
    x0 = all_cx.x.min() - margin
    x1 = all_cx.x.max() + margin
    y0 = all_cx.y.min() - margin
    y1 = all_cx.y.max() + margin
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)

    map_bbox = box(x0, y0, x1, y1)

    for _, row in target_states.iterrows():
        st_proj = row.geometry
        clipped = st_proj.intersection(map_bbox)
        if clipped.is_empty:
            continue
        pt = clipped.centroid
        code = row["state_code"]
        txt = ax.text(
            pt.x, pt.y, code,
            fontsize=14, fontweight="bold", ha="center", va="center",
            color="white", zorder=10,
        )
        txt.set_path_effects([path_effects.Stroke(linewidth=2.5, foreground="#333333"),
                              path_effects.Normal()])

    ax.set_title("Field Locations by Grower", fontweight="bold", fontsize=13)
    legend_patches = [
        Patch(facecolor=state_colors[s], edgecolor="black", label=state_labels[s])
        for s in state_colors
    ]
    ax.legend(handles=legend_patches, fontsize=9, loc="upper left")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.spines[["top", "right", "left", "bottom"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "grower_locations_map.png", dpi=150)
    plt.close(fig)
    print(f"  [weather] saved grower_locations_map.png")
