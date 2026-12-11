"""Checks on small synthetic fields whose correct answer is known in advance."""

import sys
from pathlib import Path

import numpy as np
import pytest
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make 'src' importable
from src.metrics import spatial_scores  # noqa: E402
from src.preprocessing import regrid_to, subset_region  # noqa: E402


def plane(lat, lon):
    """Synthetic field, linear in lat and lon."""
    lat, lon = xr.DataArray(lat, coords={"lat": lat}), xr.DataArray(lon, coords={"lon": lon})
    return (2 * lat + 3 * lon).rename("wind")


def test_region_crossing_greenwich_is_contiguous():
    ds = plane(np.arange(65.0, 45.0, -1), np.arange(0.0, 360.0, 1)).to_dataset()
    box = subset_region(ds, {"lat_min": 50, "lat_max": 62, "lon_min": -5, "lon_max": 10})
    np.testing.assert_array_equal(box.lon, np.arange(-5, 11))
    np.testing.assert_array_equal(box.lat, np.arange(50, 63))
    assert float(box.wind.sel(lat=50, lon=-5)) == 2 * 50 + 3 * 355  # value moved with its cell


def test_bilinear_regridding_is_exact_on_a_plane():
    coarse = plane(np.arange(48.0, 65.0, 2), np.arange(-8.0, 14.0, 2.5))
    fine = plane(np.arange(50.0, 62.1, 0.25), np.arange(-5.0, 10.1, 0.25))
    np.testing.assert_allclose(regrid_to(coarse, fine), fine)
    with pytest.raises(ValueError):
        regrid_to(coarse.sel(lon=slice(0, None)), fine)  # no silent NaN at the edges


def test_scores_for_a_constant_offset():
    reference = plane(np.arange(50.0, 62), np.arange(-5.0, 10))
    scores = spatial_scores(reference + 1.5, reference)
    assert scores == pytest.approx({"bias": 1.5, "rmse": 1.5, "pattern_corr": 1.0, "std_ratio": 1.0})
