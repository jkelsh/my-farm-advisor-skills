---
name: field-dashboard
description: Generates self-contained Bokeh HTML dashboards per agricultural field, with interactive NDVI, Precipitation, Temperature, and GDD time-series panels and automated notable-event annotations.
version: 1.0.0
author: Boreal Bytes
tags: [dashboard, ndvi, weather, gdd, bokeh, html, time-series, sentinel-2, cdl, nasa-power]
---

# field-dashboard

## Purpose

Produce a per-field interactive HTML dashboard covering all growing seasons (default 2021–2025). Each dashboard has four synchronized Bokeh panels — NDVI, Precipitation, Temperature, and GDD — with notable events (NDVI anomalies, heat waves, heavy rain, GDD milestones, frost) automatically detected and annotated.

## Start Here

Read `GUIDE.md` for setup and execution. Open `AGENTS.md` before editing.

## Output

`${DATA_PIPELINE_DATA_ROOT}/data-pipeline/eda/field-dashboard/{field_id}_dashboard.html`
