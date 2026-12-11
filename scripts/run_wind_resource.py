"""Wind resource at Dogger Bank: hourly ERA5, and daily ERA5 against daily CMIP6.

Kept separate from run_pipeline.py (monthly maps). Writes results/wind_*.csv.

Usage (from the project root):
    python scripts/run_wind_resource.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make 'src' importable
from src import config, data_loader, wind_energy as we  # noqa: E402
from src.metrics import welch_change  # noqa: E402

BIN_EDGES = np.arange(0, 45.5, 0.5)
HOURLY_10M, HOURLY_100M = "ERA5 hourly, 10 m", "ERA5 hourly, 100 m"


def load_hourly() -> pd.DataFrame:
    """ERA5 hourly speeds, computed hour by hour from u and v."""
    ds = data_loader.open_era5_hourly_point()
    return pd.DataFrame({"v10": we.wind_speed(ds.u10.values, ds.v10.values),
                         "v100": we.wind_speed(ds.u100.values, ds.v100.values)},
                        index=ds.indexes["time"]).astype("float64")


def load_daily(hourly: pd.DataFrame) -> dict:
    """Daily-mean 10 m speed for ERA5 and each model, keyed by (source, experiment).

    ERA5 is averaged to daily means because CMIP6 'day' sfcWind is a daily mean:
    comparing it with hourly values would mix resolution and model error.
    """
    daily = {(config.REFERENCE, "historical"): hourly["v10"].resample("D").mean()}
    for model, experiment in config.CMIP6_DATASETS:
        series = data_loader.open_cmip6_daily(model, experiment)[config.VARIABLE]
        index = series.indexes["time"].normalize()
        daily[(model, experiment)] = pd.Series(series.values.astype("float64"), index=index)
    return daily


def in_season(series: pd.Series, season: str) -> pd.Series:
    return series[series.index.month.isin(config.SEASONS[season])]


def extrapolation_check(hourly: pd.DataFrame) -> pd.DataFrame:
    """Fixed-exponent 100 m wind against the ERA5 100 m wind, hour by hour."""
    rows = []
    for season in config.SEASONS:
        data = in_season(hourly, season)
        estimate, truth = we.extrapolate_to_hub(data["v10"]), data["v100"]
        rows.append({
            "season": season, "era5_100m": truth.mean(), "estimated_100m": estimate.mean(),
            "bias": (estimate - truth).mean(), "bias_pct": 100 * (estimate.mean() / truth.mean() - 1),
            "rmse": np.sqrt(((estimate - truth) ** 2).mean()), "corr": estimate.corr(truth),
            "wpd_era5": we.power_density(truth), "wpd_estimated": we.power_density(estimate),
            "wpd_error_pct": 100 * (we.power_density(estimate) / we.power_density(truth) - 1),
            # Exponent that would match the mean speeds exactly.
            "alpha_from_means": np.log10(truth.mean() / data["v10"].mean()),
        })
    return pd.DataFrame(rows)


def build_tables(hourly: pd.DataFrame, daily: dict) -> dict:
    daily_100m = hourly["v100"].resample("D").mean()
    series = {  # (label, experiment) -> speed series described in the resource table
        (HOURLY_10M, "historical"): hourly["v10"], (HOURLY_100M, "historical"): hourly["v100"],
        ("ERA5 daily, 100 m", "historical"): daily_100m,
    }
    # Like-for-like group: daily 10 m wind extrapolated to 100 m, for ERA5 and the models.
    hub = {key: we.extrapolate_to_hub(value) for key, value in daily.items()}
    series |= hub

    resource, histograms = [], []
    for (label, experiment), values in series.items():
        for season in config.SEASONS:
            selected = in_season(values, season).to_numpy()
            resource.append({"source": label, "experiment": experiment, "season": season,
                             **we.resource_summary(selected)})
            density, _ = np.histogram(selected, bins=BIN_EDGES, density=True)
            histograms.append(pd.DataFrame({"source": label, "experiment": experiment, "season": season,
                                            "bin_start": BIN_EDGES[:-1], "density": density}))

    episodes = []
    for (label, experiment), values in {**hub, ("ERA5 daily, 100 m", "historical"): daily_100m}.items():
        found = we.low_wind_episodes(values)
        n_years = values.index.year.nunique()
        episodes.append({
            "source": label, "experiment": experiment,
            "low_wind_days_pct": 100 * (values < config.LOW_WIND_THRESHOLD).mean(),
            "episodes_per_year": len(found) / n_years,
            "days_in_episodes_per_year": found["length"].sum() / n_years,
            "longest_days": found["length"].max(),
        })

    yearly_indicators = {
        "mean speed (m/s)": lambda v: v.mean(),
        "power density (W/m2)": we.power_density,
        "low-wind days per year": lambda v: (v < config.LOW_WIND_THRESHOLD).sum(),
    }
    changes = []
    for model in config.MODELS:
        for name, function in yearly_indicators.items():
            hist, future = (hub[(model, e)].groupby(hub[(model, e)].index.year).apply(function).to_numpy(float)
                            for e in config.EXPERIMENTS)
            changes.append({"source": model, "indicator": name, **welch_change(hist, future)})

    table = pd.DataFrame(resource)
    return {
        "wind_resource": table, "wind_histograms": pd.concat(histograms),
        "wind_extrapolation_check": extrapolation_check(hourly),
        "wind_low_episodes": pd.DataFrame(episodes), "wind_change": pd.DataFrame(changes),
    }


def main() -> None:
    config.RESULTS_DIR.mkdir(exist_ok=True)
    hourly = load_hourly()
    for name, table in build_tables(hourly, load_daily(hourly)).items():
        table.round(4).to_csv(config.RESULTS_DIR / f"{name}.csv", index=False)
        if name != "wind_histograms":
            shown = table[table["season"] == "Annual"] if name == "wind_resource" else table
            print(f"\n{name}\n{shown.round(3).to_string(index=False)}")


if __name__ == "__main__":
    main()
