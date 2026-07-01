# Assignment 2 — Cross-Grower Field-Level EDA

## Purpose

Produces static matplotlib PNGs and CSV comparison tables analyzing field boundaries, CDL crop data, and weather across three growers (Nebraska, Iowa, Illinois), each with 10 fields.

## Story per category

### Boundaries

- **Field area distribution (all growers)** — histogram showing the spread of field sizes. Are fields mostly small (<30 ac) or is there a long tail? Nebraska's larger fields vs. Iowa/Illinois.
- **Field area by grower** — box plot revealing regional size differences. Nebraska may have larger fields (dryland farming), Illinois smaller (more fragmented).
- **Field area comparison** — descriptive stats + Kruskal-Wallis test. Are the regional differences statistically significant?

### CDL / Cropland Data Layer

- **Crop composition by grower** — stacked horizontal bars showing mean crop proportions. Does Nebraska have more grass/pasture? Is Illinois purely corn-soy?
- **Crop diversity by field** — Shannon index per field. Which growers have more monoculture vs. diversified fields?
- **Rotation intensity comparison** — corn/soybean ratio per field. Do any growers rotate more diverse crops (3+ year rotations with wheat, alfalfa)?

### Weather

- **Monthly precipitation climatology** — grouped bar chart showing seasonal rainfall patterns. Nebraska should be drier in summer; Illinois should have more consistent precipitation.
- **GDD accumulation** — cumulative growing degree days across the season. Illinois should accumulate faster; 2023 (drought) may show different patterns.
- **Growing season climate envelope** — GDD vs. precipitation scatter, each point a field-year. Shows the distinct climate regimes each grower operates in.
- **Weather cross-correlation** — correlation heatmap of monthly T2M and precipitation across growers. Do IA and IL temperature anomalies correlate? How about NE vs. IL precipitation?
- **GDD vs. yield (peak NDVI)** — scatter plot of growing season GDD vs. mean peak NDVI per field-year, colored by state with marker shapes for crop type (corn=circle, soybean=triangle). Includes per-state linear regression and Pearson r. Determines whether heat availability limits productivity.
- **Precipitation vs. yield (peak NDVI)** — same design, growing season rainfall on x-axis. Determines whether moisture is the dominant yield limiter in each state.
- **Cumulative precipitation by field** — five-panel faceted line chart (one panel per year, 2021–2025). Each field is a semi-transparent line colored by state. Reveals timing and magnitude of rainfall accumulation across states and years.
- **Cumulative GDD by field** — same structure, daily GDD (base 10°C) accumulated over DOY. Shows heat accumulation rate differences across the Corn Belt.

## Outputs

All under `${DATA_PIPELINE_DATA_ROOT}/data-pipeline/eda/assignment-2/`:

```
boundaries/
├── field_area_distribution.png
├── field_area_by_grower.png
└── field_area_stats.csv
cdl/
├── crop_composition_by_grower.png
├── crop_diversity_by_field.png
├── rotation_intensity.csv
├── rotation_intensity.png
└── rotation_kruskal.txt
weather/
├── monthly_precip_climatology.png
├── gdd_accumulation.png
├── growing_season_comparison.csv
├── growing_season_comparison.png
├── cross_correlation.csv
├── cross_correlation.png
├── gdd_vs_yield.png
├── precip_vs_yield.png
├── cumulative_precip.png
├── cumulative_gdd.png
└── gdd_precip_vs_yield.csv
```

## Run

```bash
export DATA_PIPELINE_DATA_ROOT=~/my-farm-advisor-runtime
python /path/to/skill/src/run.py
```

All outputs write to `$DATA_PIPELINE_DATA_ROOT/data-pipeline/eda/assignment-2/`.

## Dependencies

- pandas, numpy, scipy, matplotlib
- geopandas, rasterio (for boundary loading and NDVI TIFF extraction)
- Provided by the data-pipeline `.venv` at `$DATA_PIPELINE_DATA_ROOT/data-pipeline/.venv/`.

## Build notes

- No soil analysis (per spec).
- Report generation is a one-time follow-up step, not part of the reusable subskill. A standalone HTML report can be created at `$OUTPUT_DIR/field_level_eda_report.html` after the run.
- The reusable modules (`boundaries.py`, `cdl.py`, `weather.py`, `ndvi.py`) can be called independently with the `data` dict from `loader.py`.
- The NDVI yield proxy (`ndvi.py`) reads yearly composite NDVI TIFFs directly — no yield data needed from external sources. Peak NDVI (95th percentile composite) serves as a satellite-derived crop productivity proxy.
- Crop type is encoded via marker shape in yield-correlation scatter plots (circles = corn, triangles = soybeans, squares = other) to separate the crop signal from the climate signal.
- A geospatial field-locations map (`grower_locations_map.png`) is generated from field-boundary GeoJSON files and shared state outlines (`shared/geoadmin/l1_states/states_usa.geojson`).
