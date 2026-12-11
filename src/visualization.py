"""Figures. Every function takes data and returns a matplotlib Figure."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from matplotlib.colors import LinearSegmentedColormap
from scipy.stats import weibull_min

from src import config

INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"
# One fixed colour per source in every figure (palette checked for colour blindness).
COLORS = {"ERA5": INK, "EC-Earth3": "#257de0", "MPI-ESM1-2-HR": "#f47230",
          "IPSL-CM6A-LR": "#00b894", "Ensemble mean": MUTED}
MARKERS = {"ERA5": "o", "EC-Earth3": "o", "MPI-ESM1-2-HR": "s", "IPSL-CM6A-LR": "^", "Ensemble mean": "D"}
# One hue for magnitudes; two hues around neutral grey for signed differences.
SEQUENTIAL = LinearSegmentedColormap.from_list("wind", ["#cce3fd", "#6aabf1", "#257de0", "#0e3d7e"])
DIVERGING = LinearSegmentedColormap.from_list(
    "difference", ["#0e3d7e", "#257de0", "#9dc8f7", "#efefef", "#f5b0ae", "#ec4647", "#8c1f20"])

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 9, "text.color": INK,
    "axes.edgecolor": "#c2c2c2", "axes.labelcolor": MUTED, "axes.titlesize": 10,
    "axes.spines.top": False, "axes.spines.right": False,
    "xtick.color": MUTED, "ytick.color": MUTED, "savefig.dpi": 160,
})


def _draw_map(ax, field: xr.DataArray, cmap, limits: tuple, title: str):
    mesh = ax.pcolormesh(field.lon, field.lat, field, cmap=cmap, vmin=limits[0], vmax=limits[1])
    # The coastline is the edge of the sea mask: no extra map library needed.
    ax.contour(field.lon, field.lat, field.notnull(), levels=[0.5], colors=MUTED, linewidths=0.6)
    ax.set_aspect(1 / np.cos(np.deg2rad(float(field.lat.mean()))))
    ax.set_title(title, loc="left")
    ax.set_xticks([-5, 0, 5, 10], ["5°W", "0°", "5°E", "10°E"])
    ax.set_yticks([50, 54, 58, 62], ["50°N", "54°N", "58°N", "62°N"])
    return mesh


def _symmetric_limit(da: xr.DataArray) -> float:
    """Robust symmetric colour limit (98th percentile), rounded up to 0.1."""
    return float(np.ceil(10 * np.nanpercentile(np.abs(da), 98)) / 10)


def plot_bias_maps(maps: xr.Dataset, season: str = "Annual") -> plt.Figure:
    """ERA5 mean wind speed and the bias of each model."""
    data = maps.sel(season=season)
    bias = data["bias"].sel(source=config.MODELS)
    limit = _symmetric_limit(bias)
    fig, axes = plt.subplots(1, 4, figsize=(12.5, 4.1), layout="constrained", sharey=True)
    reference = data["reference_mean"]
    mean_mesh = _draw_map(axes[0], reference, SEQUENTIAL,
                          (float(reference.min()), float(reference.max())), "ERA5 mean")
    for ax, model in zip(axes[1:], config.MODELS):
        mesh = _draw_map(ax, bias.sel(source=model), DIVERGING, (-limit, limit), f"{model} − ERA5")
    fig.colorbar(mean_mesh, ax=axes[0], orientation="horizontal", label="Wind speed (m/s)", shrink=0.9)
    fig.colorbar(mesh, ax=axes[1:], orientation="horizontal", label="Bias (m/s)", shrink=0.5, extend="both")
    fig.suptitle(f"10 m wind speed, {season}, 1995–2014: ERA5 and model bias", x=0.01, ha="left")
    return fig


def plot_seasonal_cycle(cycle: pd.DataFrame) -> plt.Figure:
    """Regional-mean seasonal cycle; `cycle` is indexed by month, one column per source."""
    fig, ax = plt.subplots(figsize=(7.5, 4.2), layout="constrained")
    for source in [config.REFERENCE] + config.MODELS:
        ax.plot(cycle.index, cycle[source], color=COLORS[source], marker=MARKERS[source], markersize=5,
                linewidth=2.6 if source == config.REFERENCE else 1.8, label=source)
    ax.set_xticks(range(1, 13), list("JFMAMJJASOND"))
    ax.set_ylabel("Wind speed (m/s)")
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.legend(frameon=False, loc="upper center", ncols=2)
    ax.set_title("Seasonal cycle of 10 m wind speed, sea cells, 1995–2014", loc="left")
    return fig


def plot_change_maps(maps: xr.Dataset, season: str = "Annual") -> plt.Figure:
    """Future change per model and ensemble mean; dots where the models disagree on the sign."""
    change = maps["change"].sel(season=season)
    models = change.sel(source=config.MODELS)
    limit = _symmetric_limit(models)
    agree = np.abs(np.sign(models).sum("source")) == len(config.MODELS)
    fig, axes = plt.subplots(1, 4, figsize=(12.5, 4.3), layout="constrained", sharey=True)
    for ax, source in zip(axes, config.MODELS + [config.ENSEMBLE]):
        mesh = _draw_map(ax, change.sel(source=source), DIVERGING, (-limit, limit), source)
    disagree = (~agree & models.notnull().all("source")).isel(lat=slice(1, None, 3), lon=slice(1, None, 3))
    lat_index, lon_index = np.nonzero(disagree.values)
    axes[-1].scatter(disagree.lon[lon_index], disagree.lat[lat_index], s=3, color=INK, linewidths=0)
    fig.colorbar(mesh, ax=axes, orientation="horizontal", label="Change (m/s)", shrink=0.5, extend="both")
    fig.suptitle(f"Change in 10 m wind speed, {season}, SSP2-4.5 2041–2060 minus 1995–2014"
                 "  (dots: models disagree on the sign)", x=0.01, ha="left")
    return fig


def plot_change_by_season(change: pd.DataFrame) -> plt.Figure:
    """Regional-mean change per model and season with 95 % intervals."""
    fig, ax = plt.subplots(figsize=(7.5, 4.2), layout="constrained")
    seasons = list(config.SEASONS)
    for offset, model in zip((-0.2, 0, 0.2), config.MODELS):
        rows = change[change["source"] == model].set_index("season").loc[seasons]
        errors = [rows["change"] - rows["ci_low"], rows["ci_high"] - rows["change"]]
        ax.errorbar(np.arange(len(seasons)) + offset, rows["change"], yerr=errors, fmt=MARKERS[model],
                    color=COLORS[model], markersize=7, linewidth=1.6, label=model)
    ax.axhline(0, color=MUTED, linewidth=1)
    ax.set_xticks(range(len(seasons)), seasons)
    ax.set_ylabel("Change (m/s)")
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.08), ncols=3)
    ax.set_title("Regional change in 10 m wind speed, 2041–2060 minus 1995–2014 (SSP2-4.5)\n"
                 "Bars: 95 % interval from year-to-year variability, one run per model", loc="left")
    return fig


def plot_weibull(resource: pd.DataFrame, histograms: pd.DataFrame) -> plt.Figure:
    """Left: ERA5 hourly against daily at 100 m. Right: daily fits, models against ERA5."""
    resource = resource.query("season == 'Annual' and experiment == 'historical'").set_index("source")
    histograms = histograms.query("season == 'Annual' and experiment == 'historical'")
    speeds = np.linspace(0.05, 35, 300)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), layout="constrained", sharey=True)

    def draw_fit(ax, source, label, color):
        k, c = resource.loc[source, ["weibull_k", "weibull_c"]]
        ax.plot(speeds, weibull_min.pdf(speeds, k, scale=c), color=color, linewidth=2,
                label=f"{label}: k={k:.2f}, c={c:.1f} m/s")

    for source, label, color in [("ERA5 hourly, 100 m", "Hourly", INK), ("ERA5 daily, 100 m", "Daily mean", "#257de0")]:
        bars = histograms[histograms["source"] == source]
        axes[0].stairs(bars["density"], np.append(bars["bin_start"], bars["bin_start"].iloc[-1] + 0.5),
                       color=color, alpha=0.45, linewidth=1)
        draw_fit(axes[0], source, label, color)
    for source in [config.REFERENCE] + config.MODELS:
        draw_fit(axes[1], source, source, COLORS[source])
    axes[0].set_title("ERA5 wind at 100 m: hourly and daily mean\n(steps: data, curves: Weibull fit)", loc="left")
    axes[1].set_title("Daily means, 10 m wind extrapolated to 100 m\n(Weibull fits)", loc="left")
    axes[0].set_ylabel("Probability density (per m/s)")
    for ax in axes:
        ax.set(xlabel="Wind speed (m/s)", xlim=(0, 32))
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.legend(frameon=False)
    return fig


def plot_resource_change(change: pd.DataFrame) -> plt.Figure:
    """Future change of three yearly indicators at Dogger Bank, one panel per unit."""
    indicators = list(change["indicator"].unique())
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.8), layout="constrained")
    for ax, indicator in zip(axes, indicators):
        rows = change[change["indicator"] == indicator].set_index("source").loc[config.MODELS]
        for x, (model, row) in enumerate(rows.iterrows()):
            ax.errorbar(x, row["change"], yerr=[[row["change"] - row["ci_low"]], [row["ci_high"] - row["change"]]],
                        fmt=MARKERS[model], color=COLORS[model], markersize=7, linewidth=1.6)
        ax.axhline(0, color=MUTED, linewidth=1)
        ax.set_xticks(range(3), config.MODELS, fontsize=8)
        ax.set_xlim(-0.5, 2.5)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_title(f"Change in {indicator}", loc="left")
    fig.suptitle("Dogger Bank, 100 m (extrapolated), SSP2-4.5 2041–2060 minus 1995–2014. "
                 "Bars: 95 % interval from year-to-year variability", x=0.01, ha="left", fontsize=10)
    return fig
