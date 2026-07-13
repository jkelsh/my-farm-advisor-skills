from __future__ import annotations

from bokeh.io import output_file, save
from bokeh.layouts import column, gridplot, row
from bokeh.models import (
    BoxAnnotation,
    ColumnDataSource,
    CustomJS,
    Div,
    HoverTool,
    Label,
    Legend,
    LegendItem,
    LinearAxis,
    Range1d,
    Select,
    Span,
)
from bokeh.palettes import Category10
from bokeh.plotting import figure

from config import GDD_BASE_TEMP, HEAT_WAVE_TEMP_THRESH, FROST_TEMP_THRESH, HEAVY_RAIN_THRESH_MM


_X_PAD_DAYS = 14


def _year_color(year: int) -> str:
    return Category10[10][(year - 2020) % 10]


def _make_year_source(
    df, date_col: str = "date"
) -> dict[int, ColumnDataSource]:
    import pandas as pd
    sources: dict[int, ColumnDataSource] = {}
    for year, ydf in df.groupby(df[date_col].dt.year):
        sources[year] = ColumnDataSource(ydf.reset_index(drop=True))
    return sources


def _build_year_bounds(
    years: list[int],
    ndvi_df,
    weather_df,
    gdd_df,
    precip_df=None,
) -> dict:
    """Build per-year axis bounds with ms timestamps for CustomJS."""
    import pandas as pd

    bounds: dict[str, dict] = {}
    for y in years:
        ndvi_y = ndvi_df[ndvi_df["date"].dt.year == y] if not ndvi_df.empty else pd.DataFrame()
        wth_y = weather_df[weather_df["date"].dt.year == y] if not weather_df.empty else pd.DataFrame()
        gdd_y = gdd_df[gdd_df["date"].dt.year == y] if not gdd_df.empty else pd.DataFrame()

        # x-range
        dates = []
        if not ndvi_y.empty:
            dates.extend(ndvi_y["date"].tolist())
        if not wth_y.empty:
            dates.extend(wth_y["date"].tolist())
        if dates:
            x_min = (min(dates) - pd.Timedelta(days=_X_PAD_DAYS)).timestamp() * 1000
            x_max = (max(dates) + pd.Timedelta(days=_X_PAD_DAYS)).timestamp() * 1000
        else:
            x_min = x_max = 0

        # y1 (NDVI) — fixed range
        y1_min, y1_max = -0.1, 1.1

        # y2 (precip — capped at 125mm for daily bars)
        y2_min = 0.0
        y2_max = 100.0

        # y3 (temperature)
        if not wth_y.empty:
            t_min = float(wth_y["T2M_MIN"].min()) if "T2M_MIN" in wth_y.columns else -10
            t_max = float(wth_y["T2M_MAX"].max()) if "T2M_MAX" in wth_y.columns else 40
        else:
            t_min, t_max = -10, 40
        y3_min = t_min - 3
        y3_max = t_max + 3

        # y4 (daily GDD on primary axis)
        if not gdd_y.empty and "gdd" in gdd_y.columns:
            gdd_max = float(gdd_y["gdd"].max()) * 1.3 or 10
        else:
            gdd_max = 10
        y4_min = 0.0
        y4_max = gdd_max

        bounds[str(y)] = {
            "x1": x_min, "x2": x_max,
            "y1": [y1_min, y1_max],
            "y2": [y2_min, y2_max],
            "y3": [y3_min, y3_max],
            "y4": [y4_min, y4_max],
        }

    return bounds


def build_dashboard(
    field_id: str,
    ndvi_df,
    weather_df,
    cdl_df,
    events: dict,
    output_path: str,
    crop: str = "corn",
) -> None:
    import pandas as pd

    years = sorted(
        set(
            list(ndvi_df["date"].dt.year.unique())
            + list(weather_df["date"].dt.year.unique())
        )
    )
    if not years:
        return
    year_options = [str(y) for y in years]
    default_year = str(max(years))
    year_select = Select(title="Growing Season", value=default_year, options=year_options)

    if weather_df.empty:
        weather_df["year"] = pd.Series(dtype=int)
        weather_df["date"] = pd.Series(dtype="datetime64[ns]")
    elif "year" not in weather_df.columns:
        weather_df["year"] = weather_df["date"].dt.year

    if ndvi_df.empty:
        ndvi_df["year"] = pd.Series(dtype=int)
        ndvi_df["date"] = pd.Series(dtype="datetime64[ns]")
    elif "year" not in ndvi_df.columns:
        ndvi_df["year"] = ndvi_df["date"].dt.year

    # ═══════════════════════════════════════════
    #  GDD + cumulative precip prep
    # ═══════════════════════════════════════════
    gdd_data = weather_df.dropna(subset=["gdd"]).copy() if not weather_df.empty else pd.DataFrame()
    if not gdd_data.empty:
        gdd_data = gdd_data.sort_values("date")
        gdd_data["year"] = gdd_data["date"].dt.year
        gdd_data["cum_gdd"] = gdd_data.groupby("year")["gdd"].cumsum()
        gdd_sources = _make_year_source(gdd_data)
    else:
        gdd_sources = {}

    precip_data = weather_df.dropna(subset=["PRECTOTCORR"]).copy() if not weather_df.empty else pd.DataFrame()
    if not precip_data.empty:
        precip_data = precip_data.sort_values("date")
        precip_data["year"] = precip_data["date"].dt.year
        precip_data["cum_precip"] = precip_data.groupby("year")["PRECTOTCORR"].cumsum()
        precip_sources = _make_year_source(precip_data)
    else:
        precip_sources = {}

    # ═══════════════════════════════════════════
    #  Per-year axis bounds
    # ═══════════════════════════════════════════
    year_bounds = _build_year_bounds(years, ndvi_df, weather_df, gdd_data, precip_data)

    ndvi_sources = _make_year_source(ndvi_df) if not ndvi_df.empty else {}
    weather_sources = _make_year_source(weather_df) if not weather_df.empty else {}

    # ── Initial axis ranges (scoped to default year only) ──
    def_year_int = int(default_year)

    def _year_dates(df, col="date"):
        return df[df[col].dt.year == def_year_int][col].tolist() if not df.empty else []

    dz_dates = _year_dates(ndvi_df) + _year_dates(weather_df)
    if dz_dates:
        x_min = (min(dz_dates) - pd.Timedelta(days=_X_PAD_DAYS)).timestamp() * 1000
        x_max = (max(dz_dates) + pd.Timedelta(days=_X_PAD_DAYS)).timestamp() * 1000
    else:
        x_min = x_max = 0
    x_init = Range1d(x_min, x_max)

    y1_init = Range1d(-0.1, 1.1)

    if not weather_df.empty:
        y2_init = Range1d(0.0, 100.0)
        w_y = weather_df[weather_df["date"].dt.year == def_year_int]
        if not w_y.empty:
            t_min = float(w_y["T2M_MIN"].min()) if "T2M_MIN" in w_y.columns else -10.0
            t_max = float(w_y["T2M_MAX"].max()) if "T2M_MAX" in w_y.columns else 40.0
        else:
            t_min, t_max = -10.0, 40.0
        y3_init = Range1d(t_min - 3.0, t_max + 3.0)
    else:
        y2_init = Range1d(0.0, 10.0)
        y3_init = Range1d(-13.0, 43.0)

    if not gdd_data.empty:
        gdd_y = gdd_data[gdd_data["date"].dt.year == def_year_int]
        if not gdd_y.empty:
            gdd_max = float(gdd_y["gdd"].max()) * 1.3 or 10.0
        else:
            gdd_max = 10.0
        y4_init = Range1d(-gdd_max * 0.02, gdd_max)
    else:
        y4_init = Range1d(-2.0, 100.0)

    # ── Crop map: year → crop_name ──
    crop_map: dict[str, str] = {}
    if cdl_df is not None and not cdl_df.empty:
        for _, rrow in cdl_df.iterrows():
            y_str = str(rrow["year"])
            crop_map[y_str] = str(rrow.get("crop_name", "Unknown"))

    # ═══════════════════════════════════════════
    #  Panel 1: NDVI
    # ═══════════════════════════════════════════
    p1 = figure(
        height=300, x_axis_type="datetime",
        x_range=x_init, y_range=y1_init,
        active_scroll="wheel_zoom",
        tools="pan,box_zoom,wheel_zoom,reset,save",
        toolbar_location="above",
        sizing_mode="stretch_width",
    )
    p1.title.text = "NDVI Time Series"
    p1.xaxis.axis_label = "Date"
    p1.yaxis.axis_label = "NDVI"

    p1.add_tools(HoverTool(
        tooltips=[
            ("Date", "@date{%F}"),
            ("Mean NDVI", "@mean_ndvi{0.000}"),
        ],
        formatters={"@date": "datetime"},
    ))

    for year, src in ndvi_sources.items():
        is_def = str(year) == default_year
        color = _year_color(year)
        p1.line("date", "mean_ndvi", source=src, color=color,
                line_width=2.5 if is_def else 1.5,
                alpha=1.0 if is_def else 0.4,
                visible=is_def,
                name=f"ndvi_line_{year}")
        p1.scatter("date", "mean_ndvi", source=src, color=color,
                   size=9 if is_def else 6,
                   alpha=1.0 if is_def else 0.6,
                   visible=is_def,
                   name=f"ndvi_scatter_{year}")

    ndvi_anomalies = events.get("ndvi_anomalies", pd.DataFrame())
    if not ndvi_anomalies.empty:
        p1.scatter("date", "mean_ndvi",
                   source=ColumnDataSource(ndvi_anomalies),
                   color="red", size=12, marker="diamond",
                   name="ndvi_anomaly")

    # ═══════════════════════════════════════════
    #  Panel 2: Precipitation
    # ═══════════════════════════════════════════
    p2 = figure(
        height=300, x_axis_type="datetime",
        x_range=x_init, y_range=y2_init,
        active_scroll="wheel_zoom",
        tools="pan,box_zoom,wheel_zoom,reset,save",
        toolbar_location="above",
        sizing_mode="stretch_width",
    )
    p2.title.text = "Daily Precipitation"
    p2.xaxis.axis_label = "Date"
    p2.yaxis.axis_label = "Precipitation (mm)"

    p2.add_tools(HoverTool(
        tooltips=[
            ("Date", "@date{%F}"),
            ("Precip", "@PRECTOTCORR{0.1} mm"),
            ("Cumulative", "@cum_precip{0.0} mm"),
        ],
        formatters={"@date": "datetime"},
    ))

    for year, src in weather_sources.items():
        is_def = str(year) == default_year
        color = _year_color(year)
        p2.vbar("date", top="PRECTOTCORR", source=src,
                width=43200000, color=color,
                alpha=0.8 if is_def else 0.3,
                visible=is_def,
                name=f"precip_bar_{year}")

    for year, src in precip_sources.items():
        is_def = str(year) == default_year
        color = _year_color(year)
        p2.line("date", "cum_precip", source=src, color=color,
                line_width=2.5 if is_def else 2,
                alpha=1.0 if is_def else 0.5,
                y_range_name="cum_precip",
                visible=is_def,
                name=f"precip_cumul_{year}")

    p2.extra_y_ranges = {"cum_precip": Range1d(0, float(precip_data.groupby("year")["cum_precip"].max().max() * 1.05))} if not precip_data.empty else {}
    p2.add_layout(LinearAxis(y_range_name="cum_precip", axis_label="Cumulative Precip (mm)"), "right")

    p2.add_layout(BoxAnnotation(
        bottom=HEAVY_RAIN_THRESH_MM,
        fill_color="steelblue", fill_alpha=0.06,
        name="heavy_rain_band",
    ))

    # ═══════════════════════════════════════════
    #  Panel 3: Temperature
    # ═══════════════════════════════════════════
    p3 = figure(
        height=300, x_axis_type="datetime",
        x_range=x_init, y_range=y3_init,
        active_scroll="wheel_zoom",
        tools="pan,box_zoom,wheel_zoom,reset,save",
        toolbar_location="above",
        sizing_mode="stretch_width",
    )
    p3.title.text = "Temperature"
    p3.xaxis.axis_label = "Date"
    p3.yaxis.axis_label = "Temperature (°C)"

    p3.add_tools(HoverTool(
        tooltips=[
            ("Date", "@date{%F}"),
            ("Mean", "@T2M{0.1} °C"),
            ("Max", "@T2M_MAX{0.1} °C"),
            ("Min", "@T2M_MIN{0.1} °C"),
        ],
        formatters={"@date": "datetime"},
    ))

    for year, src in weather_sources.items():
        is_def = str(year) == default_year
        color = _year_color(year)
        p3.line("date", "T2M", source=src, color=color,
                line_width=2.5 if is_def else 1.5,
                alpha=1.0 if is_def else 0.4,
                visible=is_def,
                name=f"temp_mean_{year}")
        p3.varea("date", y1="T2M_MIN", y2="T2M_MAX", source=src,
                 color=color, alpha=0.2 if is_def else 0.08,
                 visible=is_def,
                 name=f"temp_band_{year}")

    # ── Heat stress / frost background bands ──
    p3.add_layout(BoxAnnotation(
        bottom=HEAT_WAVE_TEMP_THRESH,
        fill_color="red", fill_alpha=0.06,
        name="heat_band",
    ))
    p3.add_layout(BoxAnnotation(
        top=FROST_TEMP_THRESH,
        fill_color="navy", fill_alpha=0.06,
        name="frost_band",
    ))

    # ═══════════════════════════════════════════
    #  Panel 4: GDD
    # ═══════════════════════════════════════════
    p4 = figure(
        height=300, x_axis_type="datetime",
        x_range=x_init, y_range=y4_init,
        active_scroll="wheel_zoom",
        tools="pan,box_zoom,wheel_zoom,reset,save",
        toolbar_location="above",
        sizing_mode="stretch_width",
    )
    p4.title.text = f"Growing Degree Days (base {GDD_BASE_TEMP}°C)"
    p4.xaxis.axis_label = "Date"
    p4.yaxis.axis_label = "GDD"

    p4.add_tools(HoverTool(
        tooltips=[
            ("Date", "@date{%F}"),
            ("GDD", "@gdd{0.1}"),
            ("Cumulative", "@cum_gdd{0.0}"),
        ],
        formatters={"@date": "datetime"},
    ))

    for year, src in gdd_sources.items():
        is_def = str(year) == default_year
        color = _year_color(year)
        p4.vbar("date", top="gdd", source=src, width=43200000,
                color=color, alpha=0.8 if is_def else 0.2,
                visible=is_def,
                name=f"gdd_bar_{year}")
        p4.line("date", "cum_gdd", source=src, color=color,
                line_width=2.5 if is_def else 2,
                alpha=1.0 if is_def else 0.6,
                y_range_name="cum_gdd",
                visible=is_def,
                name=f"gdd_cumul_{year}")

    cum_gdd_global_max = float(gdd_data.groupby("year")["cum_gdd"].max().max() * 1.05) if not gdd_data.empty else 100.0
    p4.extra_y_ranges = {"cum_gdd": Range1d(-cum_gdd_global_max * 0.02, cum_gdd_global_max)}
    p4.add_layout(LinearAxis(y_range_name="cum_gdd", axis_label="Cumulative GDD"), "right")

    gdd_milestones = events.get("gdd_milestones", pd.DataFrame())
    if not gdd_milestones.empty:
        for _, ms in gdd_milestones.iterrows():
            ms_year = ms["year"]
            is_def = str(ms_year) == default_year
            ms_name = f"ms_span_{ms_year}"
            span = Span(location=ms["gdd_threshold"], dimension="width",
                        line_color="green", line_dash="dotted", line_width=1,
                        visible=is_def, name=ms_name)
            p4.add_layout(span)
            lbl = Label(
                x=ms["date"].timestamp() * 1000, y=ms["gdd_threshold"],
                text=f"{ms['stage']} ({int(ms['gdd_threshold'])} GDD)",
                text_font_size="8pt", text_color="green", y_offset=5,
                visible=is_def, name=f"ms_label_{ms_year}",
            )
            p4.add_layout(lbl)

    # ═══════════════════════════════════════════
    #  Fungal risk data
    # ═══════════════════════════════════════════
    risk_df = pd.DataFrame()
    if not weather_df.empty and "RH2M" in weather_df.columns and "T2M" in weather_df.columns:
        risk_df = weather_df.dropna(subset=["T2M", "RH2M"]).copy()
        risk_df["year"] = risk_df["date"].dt.year
        risk_df["fungal_risk"] = (
            (risk_df["RH2M"] > 80.0)
            & (risk_df["T2M"] > 15.0)
            & (risk_df["T2M"] < 30.0)
        )

    # ── Initial y-range for fungal panel (same as y3) ──
    y5_init = Range1d(y3_init.start, y3_init.end)

    # ═══════════════════════════════════════════
    #  Panel 5: Disease Risk
    # ═══════════════════════════════════════════
    p5 = figure(
        height=250, width=1000, x_axis_type="datetime",
        x_range=x_init, y_range=y5_init,
        active_scroll="wheel_zoom",
        tools="pan,box_zoom,wheel_zoom,reset,save",
        toolbar_location="above",
        sizing_mode="stretch_width",
    )
    p5.title.text = "Disease Risk Factors"
    p5.xaxis.axis_label = "Date"
    p5.yaxis.axis_label = "Temperature (°C)"

    p5.add_tools(HoverTool(
        tooltips=[
            ("Date", "@date{%F}"),
            ("Temp", "@T2M{0.1} °C"),
            ("Humidity", "@RH2M{0.0}%"),
        ],
        formatters={"@date": "datetime"},
    ))

    for year, src in weather_sources.items():
        is_def = str(year) == default_year
        color = _year_color(year)
        p5.line("date", "T2M", source=src, color=color,
                line_width=2.5 if is_def else 1.5,
                alpha=1.0 if is_def else 0.4,
                visible=is_def,
                name=f"fungal_temp_{year}")

    p5.add_layout(BoxAnnotation(
        bottom=15, top=30,
        fill_color="green", fill_alpha=0.04,
        name="fungal_temp_zone",
    ))

    for year_str in [str(y) for y in years]:
        is_def = year_str == default_year
        year_int = int(year_str)
        risk_y = risk_df[(risk_df["year"] == year_int) & (risk_df["fungal_risk"])].copy()
        if risk_y.empty:
            continue
        risk_src = ColumnDataSource(risk_y)
        p5.segment(
            x0="date", y0=y5_init.start, x1="date", y1=y5_init.end,
            source=risk_src,
            color="#ff6b6b", alpha=0.5, line_width=4,
            visible=is_def,
            name=f"fungal_risk_{year_str}",
        )

    p5.extra_y_ranges = {"rh_pct": Range1d(0, 100)}
    p5.add_layout(LinearAxis(y_range_name="rh_pct", axis_label="Relative Humidity (%)"), "right")

    for year, src in weather_sources.items():
        is_def = str(year) == default_year
        p5.line("date", "RH2M", source=src, color="purple",
                line_width=1.5, alpha=1.0 if is_def else 0.3,
                y_range_name="rh_pct", visible=is_def,
                name=f"fungal_rh_{year}")

    p5.add_layout(Span(location=80, dimension="width",
                       line_color="purple", line_dash="dashed",
                       line_width=1, name="rh_thresh_line"))

    # ── Legend ──
    temp_legend = [r for r in p5.renderers if r.name == f"fungal_temp_{default_year}"]
    rh_legend = [r for r in p5.renderers if r.name == f"fungal_rh_{default_year}"]
    legend_items = []
    if temp_legend:
        legend_items.append(LegendItem(label="Temperature (°C)", renderers=[temp_legend[0]]))
    if rh_legend:
        legend_items.append(LegendItem(label="Relative Humidity (%)", renderers=[rh_legend[0]]))
    if legend_items:
        p5.add_layout(Legend(items=legend_items, location="top_left"))

    # ═══════════════════════════════════════════
    #  Layout
    # ═══════════════════════════════════════════
    top_row = row(p1, p2, sizing_mode="stretch_width")
    bottom_row = row(p3, p4, sizing_mode="stretch_width")

    # ── Build crop composition text per year from cdl_df ──
    crop_comp_map: dict[str, str] = {}
    if cdl_df is not None and not cdl_df.empty and "composition" in cdl_df.columns:
        for _, rrow in cdl_df.iterrows():
            y_str = str(rrow["year"])
            crop_comp_map[y_str] = str(rrow["composition"])
    elif crop_map:
        for y_str, cname in crop_map.items():
            crop_comp_map[y_str] = cname

    crop_div = Div(
        text=f"<b>Crop:</b> {crop_comp_map.get(default_year, '?')}",
        sizing_mode="stretch_width",
        name="crop_display",
    )
    title_div = Div(
        text=f"<h2>Field Dashboard: {field_id}</h2>",
        sizing_mode="stretch_width",
    )

    layout = column(title_div, crop_div, year_select, top_row, bottom_row, p5, sizing_mode="stretch_width")

    # ═══════════════════════════════════════════
    #  Collect renderers for visibility toggling
    # ═══════════════════════════════════════════
    all_renderers = []
    for p in [p1, p2, p3, p4, p5]:
        for r in p.renderers:
            name = r.name or ""
            if not name:
                continue
            if name in ("ndvi_anomaly",):
                all_renderers.append(r)
                continue
            try:
                int(name.split("_")[-1])
                all_renderers.append(r)
            except (ValueError, IndexError):
                pass

    # ═══════════════════════════════════════════
    #  CustomJS callback: alpha toggling + auto-range
    # ═══════════════════════════════════════════
    cb_code = """
    const selected = cb_obj.value;

    function setAlpha(r, lineAlpha, fillAlpha, lineWidth, size) {
        if (r.glyph.line_alpha !== undefined) r.glyph.line_alpha = lineAlpha;
        if (r.glyph.fill_alpha !== undefined) r.glyph.fill_alpha = fillAlpha;
        if (r.glyph.line_width !== undefined && lineWidth !== undefined) r.glyph.line_width = lineWidth;
        if (r.glyph.size !== undefined && size !== undefined) r.glyph.size = size;
    }

    // ── Glyph visibility: only selected year visible ──
    for (let i = 0; i < all_renderers.length; i++) {
        const r = all_renderers[i];
        const parts = r.name.split('_');
        const glyphYear = parts[parts.length - 1];

        if (['ndvi_anomaly'].includes(r.name)) {
            r.visible = true;
            continue;
        }

        if (glyphYear === selected) {
            r.visible = true;
            if (r.name.includes('cumul')) setAlpha(r, 1.0, 0, 2.5);
            else if (r.name.includes('band')) setAlpha(r, 1.0, 0.2);
            else if (r.name.includes('line') || r.name.includes('mean')) setAlpha(r, 1.0, 0, 2.5);
            else if (r.name.includes('bar')) setAlpha(r, 0, 0.8);
            else if (r.name.includes('scatter')) setAlpha(r, 0, 1.0, undefined, 9);
        } else {
            r.visible = false;
        }
    }

    // ── Helper: Bokeh serializes dicts as Map (use .get) ──
    function g(m, k) { return (m && m.get) ? m.get(k) : (m ? m[k] : undefined); }

    // ── Auto-range axes to selected year ──
    const b = g(yearBounds, selected);
    if (b) {
        p1.x_range.start = g(b, "x1"); p1.x_range.end = g(b, "x2");
        p1.y_range.start = g(b, "y1")[0]; p1.y_range.end = g(b, "y1")[1];
        p2.x_range.start = g(b, "x1"); p2.x_range.end = g(b, "x2");
        p2.y_range.start = g(b, "y2")[0]; p2.y_range.end = g(b, "y2")[1];
        p3.x_range.start = g(b, "x1"); p3.x_range.end = g(b, "x2");
        p3.y_range.start = g(b, "y3")[0]; p3.y_range.end = g(b, "y3")[1];
        p4.x_range.start = g(b, "x1"); p4.x_range.end = g(b, "x2");
        p4.y_range.start = g(b, "y4")[0]; p4.y_range.end = g(b, "y4")[1];
        p5.x_range.start = g(b, "x1"); p5.x_range.end = g(b, "x2");
        p5.y_range.start = g(b, "y3")[0]; p5.y_range.end = g(b, "y3")[1];
    }
    const cropName = g(cropCompMap, selected) || '?';
    cropDiv.text = "<b>Crop:</b> " + cropName;
    """

    year_select.js_on_change(
        "value",
        CustomJS(
            args={
                "all_renderers": all_renderers,
                "yearBounds": year_bounds,
                "p1": p1, "p2": p2, "p3": p3, "p4": p4, "p5": p5,
                "cropCompMap": crop_comp_map,
                "cropDiv": crop_div,
            },
            code=cb_code,
        ),
    )

    output_file(str(output_path), title=f"Field Dashboard - {field_id}")
    save(layout)
    print(f"  [dashboard] Saved {output_path}")
