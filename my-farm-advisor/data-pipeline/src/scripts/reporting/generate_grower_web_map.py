#!/usr/bin/env python3
"""Generate a lightweight interactive Leaflet web map for each grower's fields.

Output is a self-contained HTML page per grower saved under
  growers/<grower>/derived/dashboards/grower_map.html

Usage:
  python scripts/reporting/generate_grower_web_map.py
  python scripts/reporting/generate_grower_web_map.py --grower-slug ia-winnebago-grower
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from runtime_paths import resolve_runtime_paths

_RUNTIME_PATHS = resolve_runtime_paths()
DATA_ROOT = _RUNTIME_PATHS.runtime_base
GROWERS_ROOT = DATA_ROOT / "growers"

FIELD_COLORS = [
    "#3b82f6", "#22c55e", "#f59e0b", "#ef4444", "#8b5cf6",
    "#ec4899", "#14b8a6", "#f97316", "#6366f1", "#84cc16",
]


def _safe_str(v) -> str:
    if v is None:
        return ""
    s = str(v).strip()
    return s if s else ""


def _load_json(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def _collect_farms(grower_slug: str) -> list[dict]:
    farms: list[dict] = []
    farms_dir = GROWERS_ROOT / grower_slug / "farms"
    if not farms_dir.is_dir():
        return farms
    for farm_dir in sorted(farms_dir.iterdir()):
        if not farm_dir.is_dir():
            continue
        farm_meta = _load_json(farm_dir / "farm.json")
        boundary_path = farm_dir / "boundary" / "field_boundaries.geojson"
        if not boundary_path.exists():
            continue
        try:
            boundary = json.loads(boundary_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        features = boundary.get("features", [])
        if not features:
            continue
        farms.append({
            "slug": farm_dir.name,
            "meta": farm_meta,
            "features": features,
            "boundary_path": str(boundary_path.relative_to(DATA_ROOT)),
        })
    return farms


def _generate_html(grower_slug: str, grower_meta: dict, farms: list[dict]) -> str:
    geo_features = []
    field_list_items = []
    farm_field_count = 0

    for farm_idx, farm in enumerate(farms):
        farm_slug = farm["slug"]
        farm_name = _safe_str(farm["meta"].get("display_name", farm_slug))
        for feat in farm["features"]:
            props = feat.get("properties", {})
            field_id = _safe_str(props.get("field_id", "unknown"))
            field_slug = field_id.replace(":", "-").replace(".", "-")
            area = props.get("area_acres")
            area_str = f"{float(area):.1f}" if area is not None else "?"
            county = _safe_str(props.get("county_name", ""))
            state_fips = _safe_str(props.get("state_fips", ""))
            crop = _safe_str(props.get("crop_name", ""))

            color = FIELD_COLORS[farm_field_count % len(FIELD_COLORS)]
            feat["properties"]["_color"] = color
            feat["properties"]["_grower_slug"] = grower_slug
            feat["properties"]["_grower_display"] = _safe_str(
                grower_meta.get("display_name", grower_slug)
            )
            feat["properties"]["_farm_slug"] = farm_slug
            feat["properties"]["_farm_name"] = farm_name

            geo_features.append(feat)

            field_list_items.append({
                "id": field_id,
                "area": area_str,
                "farm": farm_name,
                "county": county,
                "crop": crop,
            })
            farm_field_count += 1

    fields_json = json.dumps(geo_features)
    list_json = json.loads(fields_json)
    list_items_html = ""
    for i, item in enumerate(field_list_items):
        list_items_html += f"""
    <div class="field-list-item" onclick="zoomToField({i})">
      <span class="field-dot" style="background:{FIELD_COLORS[i % len(FIELD_COLORS)]}"></span>
      <span><strong>{item['id'][-12:]}</strong> &middot; {item['area']} ac &middot; {item['farm']}</span>
    </div>"""

    display_name = _safe_str(grower_meta.get("display_name", grower_slug))
    farm_summaries = "".join(
        f"<li>{_safe_str(f['meta'].get('display_name', f['slug']))} — {len(f['features'])} field(s)</li>"
        for f in farms
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{display_name} — Grower Field Map</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; display: flex; height: 100vh; color: #1e293b; }}
  #sidebar {{ width: 320px; min-width: 320px; background: #f8fafc; border-right: 1px solid #e2e8f0; display: flex; flex-direction: column; overflow: hidden; }}
  #sidebar-header {{ padding: 1rem; background: #1e3a5f; color: white; }}
  #sidebar-header h1 {{ font-size: 1.1rem; margin-bottom: 0.25rem; }}
  #sidebar-header p {{ font-size: 0.8rem; opacity: 0.85; }}
  #sidebar-header ul {{ font-size: 0.75rem; margin-top: 0.5rem; padding-left: 1.2rem; opacity: 0.85; }}
  #field-list {{ flex: 1; overflow-y: auto; padding: 0.5rem; }}
  .field-list-item {{ display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem; cursor: pointer; border-radius: 6px; font-size: 0.85rem; transition: background 0.15s; }}
  .field-list-item:hover {{ background: #e2e8f0; }}
  .field-dot {{ width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }}
  #map {{ flex: 1; }}
  .leaflet-popup-content {{ font-size: 0.85rem; line-height: 1.5; }}
  .leaflet-popup-content strong {{ color: #1e3a5f; }}
</style>
</head>
<body>
<div id="sidebar">
  <div id="sidebar-header">
    <h1>{display_name}</h1>
    <p>{len(geo_features)} field(s) across {len(farms)} farm(s)</p>
    <ul>{farm_summaries}</ul>
  </div>
  <div id="field-list">
    {list_items_html}
  </div>
</div>
<div id="map"></div>
<script>
var osm = L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
  attribution: '&copy; <a href="https://openstreetmap.org/copyright">OpenStreetMap</a>',
  maxZoom: 19
}});
var satellite = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
  attribution: '&copy; Esri &mdash; Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community',
  maxZoom: 19
}});
var map = L.map('map', {{ layers: [satellite], zoomControl: true }}).setView([39.8, -98.6], 4);
L.control.layers({{ 'Street Map': osm, 'Satellite': satellite }}).addTo(map);

var fieldsData = {json.dumps(list_json, indent=2)};

function fieldStyle(feature) {{
  return {{
    fillColor: feature.properties._color || '#3b82f6',
    weight: 2,
    opacity: 1,
    color: '#1e293b',
    fillOpacity: 0.55
  }};
}}

function fieldPopup(feature, layer) {{
  var p = feature.properties;
  var html = '<div style="min-width:200px">' +
    '<strong>Field:</strong> ' + (p.field_id || '?') + '<br>' +
    '<strong>Grower:</strong> ' + (p._grower_display || p._grower_slug || '?') + '<br>' +
    '<strong>Farm:</strong> ' + (p._farm_name || p._farm_slug || '?') + '<br>' +
    '<strong>Area:</strong> ' + (p.area_acres ? Number(p.area_acres).toFixed(1) + ' ac' : '?') + '<br>' +
    '<strong>County:</strong> ' + (p.county_name || '?') + '<br>' +
    '<strong>Crop:</strong> ' + (p.crop_name || '?') +
    '</div>';
  layer.bindPopup(html);
}}

var geojsonLayer = L.geoJSON(fieldsData, {{
  style: fieldStyle,
  onEachFeature: fieldPopup
}}).addTo(map);

map.fitBounds(geojsonLayer.getBounds(), {{ padding: [20, 20] }});

function zoomToField(index) {{
  var layer = geojsonLayer.getLayers()[index];
  if (layer) {{
    map.fitBounds(layer.getBounds(), {{ padding: [30, 30] }});
    layer.openPopup();
  }}
}}
</script>
</body>
</html>"""
    return html


def _discover_growers() -> list[str]:
    if not GROWERS_ROOT.is_dir():
        return []
    return sorted(
        d.name for d in GROWERS_ROOT.iterdir()
        if d.is_dir() and (d / "farms").is_dir()
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate interactive Leaflet web map for grower fields"
    )
    parser.add_argument(
        "--grower-slug", default=None,
        help="Grower slug. If omitted, processes all growers."
    )
    args = parser.parse_args()

    grower_slugs: list[str] = []
    if args.grower_slug:
        grower_slugs = [args.grower_slug]
    else:
        grower_slugs = _discover_growers()
        if not grower_slugs:
            print("No growers found under", GROWERS_ROOT)
            sys.exit(1)

    for slug in grower_slugs:
        print(f"Processing grower: {slug}")
        grower_meta = _load_json(GROWERS_ROOT / slug / "grower.json")
        farms = _collect_farms(slug)
        if not farms:
            print(f"  No farms with boundaries found for {slug}, skipping")
            continue

        html = _generate_html(slug, grower_meta, farms)
        out_dir = GROWERS_ROOT / slug / "derived" / "dashboards"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "grower_map.html"
        out_path.write_text(html, encoding="utf-8")
        size_kb = out_path.stat().st_size / 1024
        n_fields = sum(len(f["features"]) for f in farms)
        print(f"  → {out_path}  ({size_kb:.0f} KB, {n_fields} fields)")
        print()


if __name__ == "__main__":
    main()
