"""Export all figures to figures/ (run run_pipeline.py and run_wind_resource.py first)."""

import sys
from pathlib import Path

import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make 'src' importable
from src import config, visualization as viz  # noqa: E402


def main() -> None:
    if not config.MAPS_FILE.exists() or not (config.RESULTS_DIR / "wind_change.csv").exists():
        sys.exit("Results not found: run scripts/run_pipeline.py and scripts/run_wind_resource.py first.")
    maps = xr.open_dataset(config.MAPS_FILE)
    cycle = pd.read_csv(config.RESULTS_DIR / "seasonal_cycle.csv").query("experiment == 'historical'")
    cycle = cycle.pivot(index="month", columns="source", values="wind_speed")
    change = pd.read_csv(config.RESULTS_DIR / "future_change.csv")
    figures = {
        "01_bias_maps_annual": viz.plot_bias_maps(maps),
        "02_seasonal_cycle": viz.plot_seasonal_cycle(cycle),
        "03_change_maps_annual": viz.plot_change_maps(maps),
        "04_change_by_season": viz.plot_change_by_season(change),
        "05_weibull_dogger_bank": viz.plot_weibull(
            pd.read_csv(config.RESULTS_DIR / "wind_resource.csv"),
            pd.read_csv(config.RESULTS_DIR / "wind_histograms.csv")),
        "06_resource_change_dogger_bank": viz.plot_resource_change(
            pd.read_csv(config.RESULTS_DIR / "wind_change.csv")),
    }
    for name, fig in figures.items():
        fig.savefig(config.FIGURES_DIR / f"{name}.png")
        print(f"[ok] figures/{name}.png")


if __name__ == "__main__":
    main()
