"""Monthly pipeline: regrid, mask, evaluate against ERA5, compute future change.

Reads data/raw/, writes fields to data/processed/ and tables to results/.

Usage (from the project root):
    python scripts/run_pipeline.py
"""

import sys
from pathlib import Path

import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make 'src' importable
from src import config, data_loader, metrics  # noqa: E402
from src.preprocessing import (  # noqa: E402
    distance_to_coast_km, ocean_mask, period_mean, regrid_to, subset_region, to_month_start,
)


def build_monthly_fields() -> tuple:
    """Monthly wind speed on the ERA5 grid, sea only, plus distance to the coast."""
    land_full = data_loader.open_era5_land_sea_mask().rename("lsm")
    land = subset_region(land_full.to_dataset(), config.REGION)["lsm"]
    ocean = ocean_mask(land)
    # Distance uses the wider downloaded area: land just outside the region counts.
    distance = distance_to_coast_km(land_full).sel(lat=land.lat, lon=land.lon)

    era5 = subset_region(data_loader.open_era5_monthly()[["si10"]], config.REGION)["si10"]
    # float64: regional means of float32 fields accumulate avoidable rounding.
    era5 = to_month_start(era5).astype("float64").drop_vars("height", errors="ignore")

    fields = {}
    for experiment in config.EXPERIMENTS:
        sources = {config.REFERENCE: era5} if experiment == "historical" else {}
        for model in config.MODELS:
            raw = data_loader.open_cmip6(model, experiment)[config.VARIABLE].astype("float64")
            sources[model] = regrid_to(to_month_start(raw), land)
        # join="exact": stop if any time or grid differs instead of losing data.
        combined = xr.concat(sources.values(), dim=pd.Index(sources, name="source"),
                             join="exact", coords="minimal", compat="override")
        fields[experiment] = combined.where(ocean).rename(config.VARIABLE).assign_attrs(
            units="m s-1", long_name="10 m wind speed")
    return fields, ocean, distance


def build_maps(fields: dict) -> xr.Dataset:
    """Seasonal mean maps, model biases and future changes."""
    season = pd.Index(config.SEASONS, name="season")

    def by_season(da):
        return xr.concat([period_mean(da, months) for months in config.SEASONS.values()], dim=season)

    hist, future = by_season(fields["historical"]), by_season(fields["ssp245"])
    hist_models = hist.sel(source=config.MODELS)

    def with_ensemble(da):
        mean = da.mean("source").expand_dims(source=[config.ENSEMBLE])
        return xr.concat([da, mean], dim="source")

    change = future - hist_models
    return xr.Dataset({
        "reference_mean": hist.sel(source=config.REFERENCE, drop=True),
        "historical_mean": with_ensemble(hist_models),
        "bias": with_ensemble(hist_models) - hist.sel(source=config.REFERENCE, drop=True),
        "change": with_ensemble(change),
        "change_pct": with_ensemble(100 * change / hist_models),
    })


def build_tables(fields: dict, maps: xr.Dataset, distance: xr.DataArray) -> dict:
    sources = config.MODELS + [config.ENSEMBLE]

    spatial = []
    open_sea = distance > config.OPEN_SEA_KM
    for area, keep in {"all sea": distance >= 0, "open sea": open_sea}.items():
        for season in config.SEASONS:
            ref = maps["reference_mean"].sel(season=season).where(keep)
            for source in sources:
                model = maps["historical_mean"].sel(season=season, source=source).where(keep)
                spatial.append({"area": area, "season": season, "source": source,
                                **metrics.spatial_scores(model, ref)})

    regional = {exp: metrics.area_mean(da) for exp, da in fields.items()}
    ref_series = regional["historical"].sel(source=config.REFERENCE)
    temporal = [{"source": m, **metrics.temporal_scores(regional["historical"].sel(source=m), ref_series)}
                for m in config.MODELS]

    change = pd.DataFrame([
        {"season": season, "source": m,
         **metrics.change_scores(regional["historical"].sel(source=m), regional["ssp245"].sel(source=m), months)}
        for season, months in config.SEASONS.items() for m in config.MODELS])
    ensemble = pd.DataFrame([
        {"season": season, **metrics.ensemble_summary(change.loc[change.season == season, "change"])}
        for season in config.SEASONS])

    cycles = []
    for experiment, series in regional.items():
        cycle = series.groupby("time.month").mean().rename("wind_speed").to_dataframe().reset_index()
        cycles.append(cycle[["source", "month", "wind_speed"]].assign(experiment=experiment))
    return {
        "scores_spatial": pd.DataFrame(spatial), "scores_temporal": pd.DataFrame(temporal),
        "future_change": change, "future_change_ensemble": ensemble,
        "seasonal_cycle": pd.concat(cycles),
    }


def main() -> None:
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    config.RESULTS_DIR.mkdir(exist_ok=True)

    fields, ocean, distance = build_monthly_fields()
    for experiment, da in fields.items():
        da.astype("float32").to_netcdf(config.MONTHLY_FILES[experiment])
    maps = build_maps(fields)
    maps.astype("float32").to_netcdf(
        config.MAPS_FILE, encoding={name: {"zlib": True, "complevel": 9} for name in maps})
    print(f"Sea cells: {int(ocean.sum())}, of which open sea: "
          f"{int((ocean & (distance > config.OPEN_SEA_KM)).sum())}")

    for name, table in build_tables(fields, maps, distance).items():
        table.round(4).to_csv(config.RESULTS_DIR / f"{name}.csv", index=False)
        print(f"\n{name}\n{table.round(3).to_string(index=False)}")


if __name__ == "__main__":
    main()
