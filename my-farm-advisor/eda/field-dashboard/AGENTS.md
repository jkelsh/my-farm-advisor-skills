# Local Instructions

## Purpose

This folder owns the field-dashboard subskill: self-contained Bokeh HTML dashboards per field with NDVI, weather, CDL, and GDD analysis across growing seasons.

## Safe edit scope

Edits should stay in this folder and its children. Do not change parent `SKILL.md`, sibling EDA workflows, or root policy from a subskill task unless explicitly requested.

## Read nearby docs first

Read `GUIDE.md` first. For routing context read `../INDEX.md` and `../../SKILL.md`.

## Local conventions

- All runtime paths use `DATA_PIPELINE_DATA_ROOT` environment variable.
- Dashboard HTML output goes to `{RUNTIME_BASE}/growers/{grower}/farms/{farm}/fields/{field_id}/derived/reports/{field_id}_dashboard.html`.
- Shared cache (NDVI, weather, CDL CSVs) stays under `{DATA_PIPELINE_DATA_ROOT}/data-pipeline/eda/field-dashboard/cache/`.
- Each module in `src/` has a single responsibility: data acquisition (cache-first), event detection, or dashboard rendering.
- `run.py` is the single entry point — parses CLI args and calls each stage.
- Copernicus credentials are required: `COPERNICUS_USERNAME` and `COPERNICUS_PASSWORD`.
- CDL state FIPS is derived from grower slug by default (`config.py`), overridable via `--state-fips`.
- NDVI time series is always self-generated from Sentinel-2 scenes (not from pipeline composites).
- Weather checks the pipeline per-field CSV first, then falls back to NASA POWER REST API.
- CDL checks `shared/cdl/rasters/` first, then downloads from CropScape.

## Local validation

```bash
export DATA_PIPELINE_DATA_ROOT=~/my-farm-advisor-runtime
export COPERNICUS_USERNAME=your_user
export COPERNICUS_PASSWORD=your_pass

cd my-farm-advisor/eda/field-dashboard
uv run --with sentinelsat --with rasterio --with geopandas --with bokeh --with pandas --with numpy --with requests python src/run.py \
  --grower-slug ne-grower \
  --farm-slug ne-grower-nebraska \
  --field-id field_1
```

Check the field's `derived/reports/{field_id}_dashboard.html` for the output.

## Local-delta-only reminder

This nested AGENTS.md only records instructions that differ from the parent or root files. Do not duplicate root-wide asset, vendor, or validation policy here except this pointer to `../../../AGENTS.md`.
