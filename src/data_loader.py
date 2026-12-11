"""Load local ERA5 and CMIP6 files with harmonised names.

After loading, every dataset uses the same coordinate names (time, lat, lon),
latitudes ascending and longitudes in -180..180, so that the rest of the code
never needs to know where the data came from.
"""

from pathlib import Path

import xarray as xr

from src import config
from src.preprocessing import normalize_longitude

# ERA5 files from the new CDS (2024+) use these names; we rename them.
_ERA5_RENAMES = {"valid_time": "time", "latitude": "lat", "longitude": "lon"}
# Bookkeeping coordinates added by the new CDS that we do not need.
_ERA5_DROP = ["expver", "number"]


def _require_file(path: Path) -> None:
    if not Path(path).exists():
        raise FileNotFoundError(
            f"{path} not found. Run the download scripts first (see data/README.md)."
        )


def standardize_era5(ds: xr.Dataset) -> xr.Dataset:
    """Rename ERA5 coordinates, drop CDS bookkeeping, sort lat/lon."""
    ds = ds.rename({k: v for k, v in _ERA5_RENAMES.items() if k in ds.variables or k in ds.dims})
    ds = ds.drop_vars([v for v in _ERA5_DROP if v in ds.variables])
    # Gridded files: lat/lon are dimensions to normalise and sort.
    # Point time series: lat/lon are single values, nothing to sort.
    if "lon" in ds.dims:
        ds = normalize_longitude(ds)
    if "lat" in ds.dims:
        ds = ds.sortby("lat")
    return ds


def open_era5_monthly(path: Path = config.ERA5_MONTHLY_FILE) -> xr.Dataset:
    """ERA5 monthly means over the North Sea: si10 (mean speed), u10, v10."""
    _require_file(path)
    return standardize_era5(xr.open_dataset(path))


def open_era5_land_sea_mask(path: Path = config.ERA5_LSM_FILE) -> xr.DataArray:
    """ERA5 land-sea mask (fraction of land, 0 = ocean, 1 = land), time removed."""
    _require_file(path)
    lsm = standardize_era5(xr.open_dataset(path))["lsm"]
    return lsm.squeeze(drop=True) if "time" in lsm.dims else lsm


def open_era5_hourly_point(path: Path = config.ERA5_HOURLY_FILE) -> xr.Dataset:
    """ERA5 hourly u/v at 10 m and 100 m at the Dogger Bank point, 1995-2014."""
    _require_file(path)
    ds = standardize_era5(xr.open_dataset(path)).sortby("time")
    # One grid point: remove any length-1 lat/lon dimension, keep the values.
    return ds.squeeze(drop=False)


def open_cmip6(model: str, experiment: str) -> xr.Dataset:
    """North Sea subset of CMIP6 sfcWind for one model and experiment."""
    path = config.cmip6_file_path(model, experiment)
    _require_file(path)
    return xr.open_dataset(path)


def open_cmip6_daily(model: str, experiment: str) -> xr.Dataset:
    """Daily sfcWind of one model at the grid cell nearest to Dogger Bank."""
    path = config.cmip6_daily_path(model, experiment)
    _require_file(path)
    return xr.open_dataset(path)


def describe(ds: xr.Dataset, name: str) -> dict:
    """Short metadata summary used to check a dataset before analysis."""
    summary = {"name": name, "dims": dict(ds.sizes)}
    if "time" in ds.coords:
        summary["time_range"] = (str(ds.time.values[0])[:10], str(ds.time.values[-1])[:10])
        summary["calendar"] = ds.time.dt.calendar
    for var in ds.data_vars:
        da = ds[var]
        summary[var] = {
            "units": da.attrs.get("units", "MISSING"),
            "n_missing": int(da.isnull().sum()),
            "min": round(float(da.min()), 2),
            "max": round(float(da.max()), 2),
        }
    return summary
