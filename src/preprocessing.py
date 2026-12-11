"""Preprocessing helpers: coordinates, regions, regridding, masks, seasonal means."""

import numpy as np
import xarray as xr
from scipy import ndimage


def normalize_longitude(ds: xr.Dataset, lon_name: str = "lon") -> xr.Dataset:
    """Convert longitudes from 0..360 to -180..180 and sort them.

    Why it matters: the North Sea crosses the Greenwich meridian. In the 0..360
    convention (CMIP6), 5W is 355 and 10E is 10, so a simple slice(355, 10)
    returns nothing. In -180..180 the region is a contiguous slice(-5, 10).
    """
    if lon_name not in ds.coords:
        raise KeyError(f"Longitude coordinate '{lon_name}' not found in {list(ds.coords)}")
    lon = ds[lon_name]
    if lon.max() > 180:
        ds = ds.assign_coords({lon_name: ((lon + 180) % 360) - 180})
    return ds.sortby(lon_name)


def subset_region(ds: xr.Dataset, region: dict, margin: float = 0.0,
                  lat_name: str = "lat", lon_name: str = "lon") -> xr.Dataset:
    """Select a lat/lon box (with an optional margin, in degrees).

    Latitudes are sorted ascending first: ERA5 stores them north->south, and a
    slice in the wrong order would silently return an empty selection.
    """
    ds = normalize_longitude(ds, lon_name).sortby(lat_name)
    subset = ds.sel({
        lat_name: slice(region["lat_min"] - margin, region["lat_max"] + margin),
        lon_name: slice(region["lon_min"] - margin, region["lon_max"] + margin),
    })
    if subset.sizes[lat_name] == 0 or subset.sizes[lon_name] == 0:
        raise ValueError(f"Empty regional selection for region={region}; check coordinate conventions.")
    return subset


def to_month_start(da: xr.DataArray) -> xr.DataArray:
    """Stamp monthly means on the 1st of the month.

    ERA5 dates its monthly means on the 1st, CMIP6 in mid-month. Without this,
    xarray would align on exact dates and find nothing in common.
    """
    months = da["time"].values.astype("datetime64[M]").astype("datetime64[ns]")
    return da.assign_coords(time=months)


def regrid_to(da: xr.DataArray, target: xr.DataArray) -> xr.DataArray:
    """Bilinear interpolation of a model field onto the target lat/lon grid.

    This puts the data on the same points; it does not add detail: a 2.5 degree
    model stays a 2.5 degree model. Raises if the source does not cover the target.
    """
    for dim in ("lat", "lon"):
        if da[dim].min() > target[dim].min() or da[dim].max() < target[dim].max():
            raise ValueError(f"Source grid does not cover the target grid along '{dim}'")
    out = da.interp(lat=target["lat"], lon=target["lon"], method="linear")
    return out.drop_vars("height", errors="ignore")


def ocean_mask(land_fraction: xr.DataArray) -> xr.DataArray:
    """True over the main sea basin (land fraction < 0.5).

    Only the largest connected basin is kept, which removes lakes, the Irish Sea
    and the Bristol Channel: they are water, but not the North Sea area.
    """
    is_sea = (land_fraction < 0.5).values
    labels, _ = ndimage.label(is_sea, structure=np.ones((3, 3)))
    sizes = np.bincount(labels.ravel())
    sizes[0] = 0  # label 0 is land
    return land_fraction.copy(data=labels == sizes.argmax()).rename("ocean")


def distance_to_coast_km(land_fraction: xr.DataArray) -> xr.DataArray:
    """Approximate distance (km) from each cell to the nearest land cell.

    Uses one east-west cell width, taken at the mean latitude: good enough to
    separate coastal cells from the open sea, not for navigation.
    """
    km_per_deg = 111.2
    dlat = float(land_fraction.lat.diff("lat").mean()) * km_per_deg
    dlon = float(land_fraction.lon.diff("lon").mean()) * km_per_deg
    dlon *= float(np.cos(np.deg2rad(land_fraction.lat.mean())))
    distance = ndimage.distance_transform_edt((land_fraction < 0.5).values, sampling=(dlat, dlon))
    return land_fraction.copy(data=distance).rename("distance_to_coast")


def period_mean(da: xr.DataArray, months: list) -> xr.DataArray:
    """Mean over the given calendar months, weighted by the days in each month."""
    selected = da.sel(time=da["time"].dt.month.isin(months))
    return selected.weighted(selected["time"].dt.days_in_month).mean("time")


def yearly_means(da: xr.DataArray, months: list) -> xr.DataArray:
    """One day-weighted mean per calendar year over the given months.

    For DJF this groups January, February and December of the same year, not a
    continuous winter: simple, and no year is lost at the edges of the period.
    """
    selected = da.sel(time=da["time"].dt.month.isin(months))
    days = selected["time"].dt.days_in_month
    return (selected * days).groupby("time.year").sum("time") / days.groupby("time.year").sum("time")
