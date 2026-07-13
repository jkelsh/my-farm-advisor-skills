from __future__ import annotations

import os
from pathlib import Path

DATA_PIPELINE_DATA_ROOT = Path(os.environ["DATA_PIPELINE_DATA_ROOT"])
RUNTIME_BASE = DATA_PIPELINE_DATA_ROOT / "data-pipeline"

OUTPUT_DIR = RUNTIME_BASE / "eda" / "field-dashboard"
CACHE_DIR = OUTPUT_DIR / "cache"

START_YEAR = 2021
END_YEAR = 2025

GROWER_LABELS: dict[str, str] = {
    "ne-grower": "Nebraska",
    "ia-grower": "Iowa",
    "il-grower": "Illinois",
}

GROWER_STATE_FIPS: dict[str, str] = {
    "ne-grower": "31",
    "ia-grower": "19",
    "il-grower": "17",
}

GDD_BASE_TEMP = 10.0
GDD_CAP_TEMP = 30.0

CROP_GDD_MILESTONES: dict[str, dict[str, float]] = {
    "corn": {"V6": 400.0, "Silking": 1400.0, "Black Layer": 2700.0},
    "soybeans": {"R1": 700.0, "R7": 2300.0},
}

NDVI_ANOMALY_Z_THRESH = 2.0
HEAT_WAVE_TEMP_THRESH = 35.0
HEAT_WAVE_MIN_DAYS = 3
HEAVY_RAIN_THRESH_MM = 50.0
FROST_TEMP_THRESH = 0.0
FROST_SAFE_DOY_START = 120
FROST_SAFE_DOY_END = 280

SENTINEL2_CLOUD_MAX = 30
