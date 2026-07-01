from __future__ import annotations

import os
from pathlib import Path

DATA_PIPELINE_DATA_ROOT = Path(os.environ["DATA_PIPELINE_DATA_ROOT"])
RUNTIME_BASE = DATA_PIPELINE_DATA_ROOT / "data-pipeline"

GROWERS: list[tuple[str, str]] = [
    ("ne-grower", "ne-grower-nebraska"),
    ("ia-grower", "ia-grower-iowa"),
    ("il-grower", "il-grower-illinois"),
]

GROWER_LABELS: dict[str, str] = {
    "ne-grower": "Nebraska",
    "ia-grower": "Iowa",
    "il-grower": "Illinois",
}

OUTPUT_DIR = RUNTIME_BASE / "eda" / "assignment-2"

CDL_YEARS = [2021, 2022, 2023, 2024, 2025]
WEATHER_YEARS = [2021, 2022, 2023, 2024, 2025]
GDD_BASE_TEMP = 10.0
