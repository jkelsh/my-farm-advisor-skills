from __future__ import annotations

import numpy as np
import pandas as pd
import rasterio

from config import GROWERS, GROWER_LABELS, RUNTIME_BASE


def load_ndvi_proxy() -> pd.DataFrame:
    records: list[dict] = []
    for g_slug, f_slug in GROWERS:
        fields_dir = RUNTIME_BASE / "growers" / g_slug / "farms" / f_slug / "fields"
        if not fields_dir.exists():
            continue
        for field_dir in sorted(fields_dir.iterdir()):
            if not field_dir.is_dir():
                continue
            ndvi_csv = field_dir / "derived" / "tables" / "ndvi_year_crop_join.csv"
            if not ndvi_csv.exists():
                continue
            join_df = pd.read_csv(ndvi_csv)
            for _, row in join_df.iterrows():
                tif_rel = row["composite_tif"]
                tif_path = RUNTIME_BASE / tif_rel
                if not tif_path.exists():
                    continue
                with rasterio.open(tif_path) as src:
                    arr = src.read(1)
                mean_ndvi = float(np.nanmean(arr))
                if np.isnan(mean_ndvi):
                    continue
                records.append({
                    "grower": GROWER_LABELS[g_slug],
                    "field_id": row["field_id"],
                    "year": int(row["year"]),
                    "crop_name": row["crop_name"],
                    "mean_ndvi": round(mean_ndvi, 4),
                })
    return pd.DataFrame(records)
