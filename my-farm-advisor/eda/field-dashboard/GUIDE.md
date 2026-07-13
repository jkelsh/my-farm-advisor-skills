---
name: field-dashboard
description: Generate self-contained Bokeh HTML dashboards per agricultural field with interactive NDVI, Precipitation, Temperature, and GDD time-series panels and automated notable-event annotations.
version: 1.0.0
author: Boreal Bytes
tags: [dashboard, ndvi, sentinel-2, weather, nasa-power, cdl, gdd, bokeh, time-series]
---

# Field Dashboard Guide

## Purpose

Generate one interactive Bokeh HTML dashboard per field covering all growing seasons (default 2021–2025). Each dashboard has four synchronized panels — NDVI, Precipitation, Temperature, and GDD — with automatically detected and annotated notable events.

## Data Sources

The dashboard skill is self-contained and generates its own data:

| Panel | Source | Acquisition |
|-------|--------|-------------|
| **NDVI** | Copernicus Sentinel-2 Level-2A | `sentinelsat` search → download → B04/B08 JP2 → NDVI computation → clip to field boundary |
| **Precipitation** | NASA POWER (AG community) | REST API `daily/point` — `PRECTOTCORR` |
| **Temperature** | NASA POWER (AG community) | REST API `daily/point` — `T2M`, `T2M_MAX`, `T2M_MIN` |
| **GDD** | Derived from NASA POWER | `max(0, avg(TMAX, TMIN) - T_BASE)` with base 10°C, cap 30°C |
| **CDL** (for context) | USDA NASS CropScape | State-level GeoTIFF download → clip to field → dominant crop per year |

All data is cached under `${DATA_PIPELINE_DATA_ROOT}/data-pipeline/eda/field-dashboard/cache/` on first fetch. Subsequent runs load from cache unless `--force` is used.

## Prerequisites

```bash
# UV package manager
curl -LsSf https://astral.sh/uv/install.sh | sh

# Copernicus Data Space account (free, required for NDVI)
# Register at: https://dataspace.copernicus.eu/
export COPERNICUS_USERNAME='your_email'
export COPERNICUS_PASSWORD='your_password'
```

## Dependencies

```bash
cd my-farm-advisor/eda/field-dashboard
uv venv .venv
source .venv/bin/activate
uv pip install bokeh pandas numpy sentinelsat rasterio geopandas shapely requests
```

## Quick Start

```bash
export DATA_PIPELINE_DATA_ROOT=~/my-farm-advisor-runtime
export COPERNICUS_USERNAME='your_email'
export COPERNICUS_PASSWORD='your_password'

cd my-farm-advisor/eda/field-dashboard

# Generate dashboard for all fields in the Iowa farm
uv run python src/run.py \
  --grower-slug ia-grower \
  --farm-slug ia-grower-iowa
```

Open the output file:

```bash
open ${DATA_PIPELINE_DATA_ROOT}/data-pipeline/eda/field-dashboard/field_1_dashboard.html
```

## Usage Examples

### Single field

```bash
uv run python src/run.py \
  --grower-slug ne-grower \
  --farm-slug ne-grower-nebraska \
  --field-id field_1
```

### Multiple specific fields

```bash
uv run python src/run.py \
  --grower-slug ne-grower \
  --farm-slug ne-grower-nebraska \
  --field-ids field_1 field_2 field_3
```

### All fields in a farm

```bash
uv run python src/run.py \
  --grower-slug il-grower \
  --farm-slug il-grower-illinois
```

### Explicit state FIPS (overrides grower lookup)

```bash
uv run python src/run.py \
  --grower-slug ne-grower \
  --farm-slug ne-grower-nebraska \
  --state-fips 31 \
  --field-id field_1
```

### Soybean GDD milestones

```bash
uv run python src/run.py \
  --grower-slug ia-grower \
  --farm-slug ia-grower-iowa \
  --field-id field_1 \
  --crop soybeans
```

### Force regenerate all cached data

```bash
uv run python src/run.py \
  --grower-slug ia-grower \
  --farm-slug ia-grower-iowa \
  --field-id field_1 \
  --force
```

## Dashboard Layout

```
+----------------------------------------------------+
|  Field Dashboard: field_1                          |
|  Crop: corn | Years: 2021–2025                     |
+----------------------------------------------------+
|  Growing Season: [All Years ▼]                     |
+----------------------------+-----------------------+
|  NDVI Time Series           | Daily Precipitation   |
|  [line + scatter + IQR]     | [bars + cumulative]   |
|  ◆ Anomaly markers          | ▲ Heavy rain markers  |
+----------------------------+-----------------------+
|  Temperature                | GDD (base 10°C)      |
|  [mean line + min/max band] | [daily bars + cumul]  |
|  🔥 Heat wave spans         | --- Milestone lines   |
|  ❄ Frost markers            | Stage labels          |
+----------------------------+-----------------------+
```

### Interactive Controls

- **Year selector** — switch between years; non-selected years are dimmed for context
- **Legend** — click any legend entry to hide/show that year
- **Hover tooltips** — detailed values on mouseover
- **Pan/zoom** — box zoom, wheel zoom, pan, reset
- **Save** — export the current view as PNG

## Notable Events Detected

| Event | Detection Rule | Annotation |
|-------|---------------|------------|
| **NDVI Anomaly** | z-score > 2σ from field mean | Red diamond markers |
| **Heat Wave** | TMAX > 35°C for ≥3 consecutive days | Dashed red span + orange circle |
| **Heavy Rain** | PRECTOTCORR > 50mm/day | Red triangle markers |
| **Frost/Freeze** | TMIN < 0°C outside DOY 120–280 | Navy asterisk markers |
| **GDD Milestone** | Cumulative GDD crosses threshold | Green dotted line + label |

GDD milestones per crop:

| Crop | Milestone | GDD (base 10°C) |
|------|-----------|-----------------|
| Corn | V6 (6-leaf collar) | 400 |
| Corn | Silking (R1) | 1400 |
| Corn | Black Layer (R6) | 2700 |
| Soybeans | Beginning Bloom (R1) | 700 |
| Soybeans | Beginning Maturity (R7) | 2300 |

## Output Files

```
# Dashboard HTML (per-field, inside the field's derived directory)
{RUNTIME_BASE}/growers/{grower}/farms/{farm}/fields/{field_id}/derived/reports/{field_id}_dashboard.html

# Shared cache (reused across runs and fields)
{DATA_PIPELINE_DATA_ROOT}/data-pipeline/eda/field-dashboard/cache/
├── ndvi_{field_id}.csv       # Cached NDVI time series
├── weather_{field_id}.csv    # Cached NASA POWER weather
└── cdl_{field_id}.csv        # Cached CDL crop history
```

## Known Grower State FIPS Mapping

| Grower Slug | State | FIPS |
|------------|-------|------|
| `ne-grower` | Nebraska | 31 |
| `ia-grower` | Iowa | 19 |
| `il-grower` | Illinois | 17 |

## Environment Variables

| Variable | Required | Purpose |
|----------|----------|---------|
| `DATA_PIPELINE_DATA_ROOT` | Yes | Path to data-pipeline runtime root |
| `COPERNICUS_USERNAME` | Yes (NDVI) | Copernicus Data Space email |
| `COPERNICUS_PASSWORD` | Yes (NDVI) | Copernicus Data Space password |
| `COPERNICUS_API_URL` | No | API endpoint override |

## Field Boundary Resolution

Boundaries are read from the data-pipeline runtime:

```
{RUNTIME_BASE}/growers/{grower}/farms/{farm}/fields/{field_id}/boundaries.geojson
```

## Troubleshooting

| Symptom | Likely Cause | Fix |
|---------|-------------|-----|
| `COPERNICUS_USERNAME not set` | Missing credentials | Export both `COPERNICUS_USERNAME` and `COPERNICUS_PASSWORD` |
| `Fields directory not found` | Data-pipeline not seeded | Run `data-pipeline/scripts/install.sh --seed-*` first |
| No NDVI data returned | S-2 filters too strict | Widen date range or increase `SENTINEL2_CLOUD_MAX` in `config.py` |
| No weather data | API connectivity | Check internet; NASA POWER is free and keyless |
| CDL download fails | CropScape unavailable | CDL is seasonal; retry or use cached rasters |
| Bokeh HTML is blank | No data for field | Check logs — field may have no overlapping Sentinel-2 scenes |

## References

- [sentinelsat API](https://sentinelsat.readthedocs.io/)
- [NASA POWER Docs](https://power.larc.nasa.gov/docs/)
- [CropScape](https://nassgeodata.gmu.edu/CropScape/)
- [Bokeh Documentation](https://docs.bokeh.org/)
- [CDL Crop Codes](https://www.nass.usda.gov/Research_and_Science/Cropland/sarsfaqs2.php)
