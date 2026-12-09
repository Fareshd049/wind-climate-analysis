"""Preprocessing helpers: coordinates, regional selection.

More functions (wind speed from u/v, seasonal means, regridding) are added in
the next objectives.
"""

import xarray as xr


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
