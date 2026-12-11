"""WindClimate dashboard. It only reads the small versioned files in results/.

Run from the project root:
    streamlit run app.py
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import xarray as xr
from scipy.stats import weibull_min

from src import config

INK, MUTED, GRID, LAND = "#191919", "#666666", "#e7e7e7", "#f4f4f2"
COLORS = {"ERA5": INK, "EC-Earth3": "#257de0", "MPI-ESM1-2-HR": "#f47230",
          "IPSL-CM6A-LR": "#00b894", "Ensemble mean": MUTED}
SEQUENTIAL = ["#cce3fd", "#6aabf1", "#257de0", "#0e3d7e"]
DIVERGING = ["#0e3d7e", "#257de0", "#9dc8f7", "#efefef", "#f5b0ae", "#ec4647", "#8c1f20"]
BIAS_LIMIT, CHANGE_LIMIT = 2.0, 0.8  # m/s, fixed so that models and seasons stay comparable
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SEASON_LABELS = {"Annual": "Annual", "DJF": "Winter (DJF)", "MAM": "Spring (MAM)",
                 "JJA": "Summer (JJA)", "SON": "Autumn (SON)"}
TABLES = ["scores_spatial", "scores_temporal", "future_change", "future_change_ensemble", "seasonal_cycle",
          "wind_resource", "wind_histograms", "wind_extrapolation_check", "wind_low_episodes", "wind_change"]


@st.cache_data
def load_results() -> tuple:
    maps = xr.load_dataset(config.MAPS_FILE)
    return maps, {name: pd.read_csv(config.RESULTS_DIR / f"{name}.csv") for name in TABLES}


def style(fig: go.Figure, height: int = 400, **layout) -> go.Figure:
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=40, b=10), font_color=INK,
                      plot_bgcolor="white", legend=dict(orientation="h", y=-0.2), **layout)
    fig.update_xaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


def map_figure(field: xr.DataArray, title: str, colors: list, limits: tuple) -> go.Figure:
    fig = go.Figure(go.Heatmap(
        x=field.lon, y=field.lat, z=field.values, colorscale=colors, zmin=limits[0], zmax=limits[1],
        hovertemplate="%{y:.2f}°N, %{x:.2f}°E<br>%{z:.2f} m/s<extra></extra>",
        colorbar=dict(title="m/s", thickness=12)))
    style(fig, height=460, title=title)
    fig.update_layout(plot_bgcolor=LAND)
    fig.update_xaxes(showgrid=False, ticksuffix="°", constrain="domain")
    # One degree of latitude is longer than one degree of longitude at 56N.
    fig.update_yaxes(showgrid=False, ticksuffix="°", scaleanchor="x", scaleratio=1 / np.cos(np.deg2rad(56)))
    return fig


def maps_tab(maps: xr.Dataset, source: str, season: str) -> None:
    data = maps.sel(season=season)
    reference, bias = data["reference_mean"], data["bias"].sel(source=source)
    change = data["change"].sel(source=source)
    left, middle, right = st.columns(3)
    left.plotly_chart(map_figure(reference, "ERA5 mean, 1995–2014", SEQUENTIAL, (4, 11)), width="stretch")
    middle.plotly_chart(map_figure(bias, f"Bias: {source} − ERA5", DIVERGING, (-BIAS_LIMIT, BIAS_LIMIT)),
                        width="stretch")
    fig = map_figure(change, f"Change: {source}", DIVERGING, (-CHANGE_LIMIT, CHANGE_LIMIT))
    if source == config.ENSEMBLE:
        signs = np.sign(data["change"].sel(source=config.MODELS)).sum("source")
        disagree = ((np.abs(signs) < 3) & change.notnull()).isel(lat=slice(1, None, 3), lon=slice(1, None, 3))
        i, j = np.nonzero(disagree.values)
        fig.add_scatter(x=disagree.lon.values[j], y=disagree.lat.values[i], mode="markers",
                        marker=dict(size=3, color=INK), hoverinfo="skip", showlegend=False)
    right.plotly_chart(fig, width="stretch")
    st.caption("Change = SSP2-4.5 2041–2060 minus 1995–2014. Colour scales are fixed for all models and seasons; "
               "values beyond the ends take the end colour. Dots on the ensemble mean: the three models do not "
               "agree on the sign. Large biases along the coast mostly come from coarse cells mixing land and sea.")


def cycle_tab(cycle: pd.DataFrame, models: list) -> None:
    fig = go.Figure()
    for source in [config.REFERENCE] + models:
        for experiment, dash in (("historical", "solid"), ("ssp245", "dot")):
            rows = cycle[(cycle["source"] == source) & (cycle["experiment"] == experiment)].sort_values("month")
            if rows.empty:
                continue  # ERA5 has no future
            period = "1995–2014" if experiment == "historical" else "2041–2060"
            fig.add_scatter(x=MONTH_NAMES, y=rows["wind_speed"], name=f"{source}, {period}",
                            mode="lines+markers", line=dict(color=COLORS[source], dash=dash, width=2),
                            marker_size=6, hovertemplate="%{y:.2f} m/s")
    style(fig, height=470, title="Mean seasonal cycle of 10 m wind speed over the sea", hovermode="x unified")
    fig.update_yaxes(title="Wind speed (m/s)")
    st.plotly_chart(fig, width="stretch")
    st.caption("Regional mean of monthly data. The season filter does not apply here.")


def weibull_tab(tables: dict, models: list, season: str) -> None:
    resource = tables["wind_resource"].query("season == @season")
    histograms = tables["wind_histograms"].query("season == @season")
    speeds = np.linspace(0.05, 35, 300)

    def add_fit(fig, source, experiment, name, color, dash="solid"):
        row = resource[(resource["source"] == source) & (resource["experiment"] == experiment)].iloc[0]
        label = f"{name}: k={row.weibull_k:.2f}, c={row.weibull_c:.1f} m/s"
        fig.add_scatter(x=speeds, y=weibull_min.pdf(speeds, row.weibull_k, scale=row.weibull_c), name=label,
                        mode="lines", line=dict(color=color, dash=dash, width=2), hoverinfo="skip")

    left, right = st.columns(2)
    hourly = "ERA5 hourly, 100 m"
    bars = histograms[histograms["source"] == hourly]
    fig = go.Figure(go.Bar(x=bars["bin_start"] + 0.25, y=bars["density"], width=0.45, marker_color="#9dc8f7",
                           name="ERA5 hourly wind", hovertemplate="%{x:.2f} m/s: %{y:.3f}<extra></extra>"))
    add_fit(fig, hourly, "historical", "Weibull fit", INK)
    style(fig, title="Actual resource: ERA5 hourly wind at 100 m", height=440, xaxis_range=[0, 32])
    left.plotly_chart(fig, width="stretch")

    fig = go.Figure()
    add_fit(fig, config.REFERENCE, "historical", "ERA5", INK)
    for model in models:
        add_fit(fig, model, "historical", f"{model} 1995–2014", COLORS[model])
        add_fit(fig, model, "ssp245", f"{model} 2041–2060", COLORS[model], "dot")
    style(fig, title="Models against ERA5: daily means, Weibull fits", height=440, xaxis_range=[0, 32])
    right.plotly_chart(fig, width="stretch")
    st.caption("Vertical axes: probability density per m/s; horizontal axes: wind speed in m/s at Dogger Bank. "
               "Right panel: 10 m daily means extrapolated to 100 m with a fixed exponent (0.11). "
               "Do not compare the two panels: daily averaging removes peaks and calm hours.")

    st.dataframe(resource.drop(columns="season"), hide_index=True, width="stretch",
                 column_config=number_columns(resource, {"wpd": "%.0f", "wpd_weibull_error_pct": "%.1f"}))
    st.caption("p50, p90, p99: percentiles of wind speed (m/s). wpd: power density in the wind (W/m²), "
               "not turbine production.")


def number_columns(table: pd.DataFrame, formats: dict | None = None) -> dict:
    formats = formats or {}
    return {name: st.column_config.NumberColumn(format=formats.get(name, "%.2f"))
            for name in table.select_dtypes("float").columns}


def scores_tab(tables: dict, sources: list, season: str) -> None:
    def show(title, table, note):
        st.subheader(title)
        st.dataframe(table, hide_index=True, width="stretch", column_config=number_columns(table))
        st.caption(note)

    spatial = tables["scores_spatial"].query("season == @season and source in @sources")
    show("Maps against ERA5", spatial,
         "bias and rmse in m/s. Open sea: more than 100 km from the coast. std_ratio: spatial contrast, 1 is ideal.")
    show("Regional time series against ERA5 (all months)", tables["scores_temporal"].query("source in @sources"),
         "cycle_*: mean seasonal cycle. anomaly_corr is expected near 0: climate models do not follow "
         "the weather of individual years.")
    show("Future change of the regional mean", tables["future_change"].query("season == @season and source in @sources"),
         "Change in m/s with a 95 % interval from year-to-year variability only (one run per model).")
    show("Dogger Bank, yearly indicators at 100 m", tables["wind_change"].query("source in @sources"),
         "Whole-year values. Same interval definition.")


def main() -> None:
    st.set_page_config(page_title="WindClimate", layout="wide")
    st.title("WindClimate: North Sea wind in CMIP6 and ERA5")
    if not config.MAPS_FILE.exists() or any(not (config.RESULTS_DIR / f"{t}.csv").exists() for t in TABLES):
        st.error("Results not found. Run scripts/run_pipeline.py and scripts/run_wind_resource.py first.")
        st.stop()
    maps, tables = load_results()

    left, right = st.columns(2)
    source = left.selectbox("Model", [config.ENSEMBLE] + config.MODELS)
    season = right.selectbox("Season", list(config.SEASONS), format_func=SEASON_LABELS.get)
    models = config.MODELS if source == config.ENSEMBLE else [source]

    bias = tables["scores_spatial"].query("area == 'all sea' and season == @season and source == @source").iloc[0]
    if source == config.ENSEMBLE:
        row = tables["future_change_ensemble"].query("season == @season").iloc[0]
        change, detail = row["mean"], f"range of the 3 models: {row['min']:+.2f} to {row['max']:+.2f}"
    else:
        row = tables["future_change"].query("season == @season and source == @source").iloc[0]
        change, detail = row["change"], f"95 % interval: {row['ci_low']:+.2f} to {row['ci_high']:+.2f}"
    tiles = st.columns(3)
    tiles[0].metric("Bias against ERA5", f"{bias['bias']:+.2f} m/s")
    tiles[1].metric("RMSE of the mean map", f"{bias['rmse']:.2f} m/s")
    tiles[2].metric("Future change", f"{change:+.2f} m/s")
    tiles[0].caption("10 m wind, mean over all sea cells, 1995–2014")
    tiles[1].caption("typical local error, 1995–2014")
    tiles[2].caption(f"2041–2060 minus 1995–2014; {detail}")

    tabs = st.tabs(["Maps", "Seasonal cycle", "Weibull and resource", "Scores"])
    with tabs[0]:
        maps_tab(maps, source, season)
    with tabs[1]:
        cycle_tab(tables["seasonal_cycle"], models)
    with tabs[2]:
        weibull_tab(tables, models, season)
    with tabs[3]:
        scores_tab(tables, models + ([config.ENSEMBLE] if source == config.ENSEMBLE else []), season)


main()
