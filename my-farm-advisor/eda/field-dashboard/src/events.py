from __future__ import annotations

import numpy as np
import pandas as pd

from config import (
    CROP_GDD_MILESTONES,
    FROST_SAFE_DOY_END,
    FROST_SAFE_DOY_START,
    FROST_TEMP_THRESH,
    GDD_BASE_TEMP,
    HEAT_WAVE_MIN_DAYS,
    HEAT_WAVE_TEMP_THRESH,
    HEAVY_RAIN_THRESH_MM,
    NDVI_ANOMALY_Z_THRESH,
)


def detect_ndvi_anomalies(
    ndvi_df: pd.DataFrame,
    z_thresh: float = NDVI_ANOMALY_Z_THRESH,
) -> pd.DataFrame:
    if ndvi_df.empty or "mean_ndvi" not in ndvi_df.columns:
        return pd.DataFrame()

    df = ndvi_df.dropna(subset=["mean_ndvi"]).copy()
    if len(df) < 3:
        return pd.DataFrame()

    mean = df["mean_ndvi"].mean()
    std = df["mean_ndvi"].std()
    if std == 0:
        return pd.DataFrame()

    df["z_score"] = (df["mean_ndvi"] - mean) / std
    anomalies = df[df["z_score"].abs() > z_thresh].copy()
    anomalies["event_type"] = "NDVI Anomaly"
    anomalies["severity"] = anomalies["z_score"].apply(
        lambda z: "High" if abs(z) > 3.0 else "Moderate"
    )
    anomalies["description"] = anomalies.apply(
        lambda r: (
            f"NDVI={r['mean_ndvi']:.3f} "
            f"(z={r['z_score']:.2f}) — "
            f"{'Unusually low' if r['z_score'] < 0 else 'Unusually high'} "
            f"vegetation response"
        ),
        axis=1,
    )
    return anomalies.reset_index(drop=True)


def detect_heat_waves(weather_df: pd.DataFrame) -> pd.DataFrame:
    if weather_df.empty or "T2M_MAX" not in weather_df.columns:
        return pd.DataFrame()

    df = weather_df.dropna(subset=["T2M_MAX"]).copy()
    df = df.sort_values("date").reset_index(drop=True)

    hot = df["T2M_MAX"] > HEAT_WAVE_TEMP_THRESH
    df["heat_wave_id"] = (hot != hot.shift(1)).cumsum()

    events: list[dict] = []
    for hw_id, group in df[hot].groupby("heat_wave_id"):
        if len(group) >= HEAT_WAVE_MIN_DAYS:
            events.append(
                {
                    "date": group["date"].iloc[0],
                    "end_date": group["date"].iloc[-1],
                    "event_type": "Heat Wave",
                    "severity": (
                        "Extreme" if group["T2M_MAX"].max() > 40
                        else "High"
                    ),
                    "description": (
                        f"Heat wave: {len(group)} consecutive days "
                        f"with TMAX > {HEAT_WAVE_TEMP_THRESH}°C "
                        f"(peak {group['T2M_MAX'].max():.1f}°C)"
                    ),
                    "duration_days": len(group),
                    "peak_temp": group["T2M_MAX"].max(),
                }
            )

    return pd.DataFrame(events)


def detect_heavy_rain(weather_df: pd.DataFrame) -> pd.DataFrame:
    if weather_df.empty or "PRECTOTCORR" not in weather_df.columns:
        return pd.DataFrame()

    df = weather_df.dropna(subset=["PRECTOTCORR"]).copy()
    heavy = df[df["PRECTOTCORR"] > HEAVY_RAIN_THRESH_MM]

    if heavy.empty:
        return pd.DataFrame()

    result = heavy.copy()
    result["event_type"] = "Heavy Rain"
    result["severity"] = result["PRECTOTCORR"].apply(
        lambda v: "Extreme" if v > 100 else "High"
    )
    result["description"] = result["PRECTOTCORR"].apply(
        lambda v: f"Heavy rain: {v:.1f} mm in one day"
    )
    return result[["date", "event_type", "severity", "description", "PRECTOTCORR"]].reset_index(
        drop=True
    )


def detect_frost(weather_df: pd.DataFrame) -> pd.DataFrame:
    if weather_df.empty or "T2M_MIN" not in weather_df.columns:
        return pd.DataFrame()

    df = weather_df.dropna(subset=["T2M_MIN", "date"]).copy()
    df = df.sort_values("date").reset_index(drop=True)
    df["doy"] = df["date"].dt.dayofyear

    frost = df[
        (df["T2M_MIN"] < FROST_TEMP_THRESH)
        & (
            (df["doy"] < FROST_SAFE_DOY_START)
            | (df["doy"] > FROST_SAFE_DOY_END)
        )
    ].copy()

    if frost.empty:
        return pd.DataFrame()

    frost["frost_group"] = (
        frost["date"].diff().dt.days.ne(1).cumsum()
    )

    events: list[dict] = []
    for _, group in frost.groupby("frost_group"):
        first = group.iloc[0]
        last = group.iloc[-1]
        min_temp = group["T2M_MIN"].min()
        if len(group) == 1:
            desc = (
                f"Frost: TMIN={first['T2M_MIN']:.1f}°C on "
                f"{first['date'].strftime('%b %d, %Y')}"
            )
        else:
            desc = (
                f"Frost: {len(group)} consecutive days, "
                f"lowest {min_temp:.1f}°C "
                f"({first['date'].strftime('%b %d')}–"
                f"{last['date'].strftime('%b %d, %Y')})"
            )
        events.append({
            "date": first["date"],
            "event_type": "Frost/Freeze",
            "severity": "Severe" if min_temp < -5 else "Moderate",
            "description": desc,
            "T2M_MIN": min_temp,
        })

    return pd.DataFrame(events)


def detect_gdd_milestones(
    weather_df: pd.DataFrame,
    crop_map: dict[str, str] | None = None,
) -> pd.DataFrame:
    if weather_df.empty or "gdd" not in weather_df.columns:
        return pd.DataFrame()

    df = weather_df.dropna(subset=["date", "gdd"]).copy()
    df = df.sort_values("date").reset_index(drop=True)
    df["cum_gdd"] = df.groupby(df["date"].dt.year)["gdd"].cumsum()

    events: list[dict] = []
    for year, ydf in df.groupby(df["date"].dt.year):
        year_str = str(year)
        if crop_map and year_str in crop_map:
            cdl_name = crop_map[year_str].lower()
            milestones = {}
            for key, ms in CROP_GDD_MILESTONES.items():
                if key in cdl_name:
                    milestones.update(ms)
            if not milestones:
                continue
        else:
            continue

        ydf = ydf.sort_values("date")
        for stage_name, threshold in milestones.items():
            crossing = ydf[ydf["cum_gdd"] >= threshold]
            if not crossing.empty:
                cross_date = crossing.iloc[0]["date"]
                events.append(
                    {
                        "date": cross_date,
                        "event_type": f"GDD Milestone: {stage_name}",
                        "severity": "Info",
                        "description": (
                            f"{stage_name} reached "
                            f"({int(threshold)} GDD, {cdl_name}) on "
                            f"{cross_date.strftime('%b %d, %Y')}"
                        ),
                        "stage": stage_name,
                        "gdd_threshold": threshold,
                        "year": year,
                    }
                )

    return pd.DataFrame(events)


def _build_crop_map(cdl_df: pd.DataFrame | None) -> dict[str, str]:
    if cdl_df is None or cdl_df.empty:
        return {}
    return {str(row["year"]): str(row.get("crop_name", "")) for _, row in cdl_df.iterrows()}


def detect_all_events(
    ndvi_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    cdl_df: pd.DataFrame | None = None,
    crop: str = "corn",
) -> dict[str, pd.DataFrame]:
    crop_map = _build_crop_map(cdl_df)
    return {
        "ndvi_anomalies": detect_ndvi_anomalies(ndvi_df),
        "heat_waves": detect_heat_waves(weather_df),
        "heavy_rain": detect_heavy_rain(weather_df),
        "frost": detect_frost(weather_df),
        "gdd_milestones": detect_gdd_milestones(weather_df, crop_map),
    }
