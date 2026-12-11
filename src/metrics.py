"""Evaluation metrics. All spatial statistics are weighted by cell area."""

import numpy as np
import pandas as pd
import xarray as xr
from scipy import stats

from src.preprocessing import yearly_means


def area_weights(da: xr.DataArray) -> xr.DataArray:
    """Cell area is proportional to cos(latitude) on a regular lat/lon grid."""
    return np.cos(np.deg2rad(da["lat"]))


def area_mean(da: xr.DataArray) -> xr.DataArray:
    """Area-weighted regional mean; masked (NaN) cells are ignored."""
    return da.weighted(area_weights(da)).mean(["lat", "lon"])


def spatial_scores(model: xr.DataArray, reference: xr.DataArray) -> dict:
    """Compare two time-mean maps.

    bias          average error; opposite local errors can cancel out
    rmse          typical local error, includes the bias
    pattern_corr  is the geography right? blind to bias and amplitude
    std_ratio     model / reference spatial contrast (1 = right amplitude)
    """
    valid = model.notnull() & reference.notnull()
    model, reference = model.where(valid), reference.where(valid)
    error = model - reference
    model_anom, ref_anom = model - area_mean(model), reference - area_mean(reference)
    model_std = np.sqrt(area_mean(model_anom**2))
    ref_std = np.sqrt(area_mean(ref_anom**2))
    return {
        "bias": float(area_mean(error)),
        "rmse": float(np.sqrt(area_mean(error**2))),
        "pattern_corr": float(area_mean(model_anom * ref_anom) / (model_std * ref_std)),
        "std_ratio": float(model_std / ref_std),
    }


def temporal_scores(model: xr.DataArray, reference: xr.DataArray) -> dict:
    """Compare two regional-mean monthly series.

    Free-running climate models do not reproduce the weather of a given year:
    the mean seasonal cycle is comparable, the month-by-month anomalies are not.
    anomaly_corr is reported only to make that visible (expected close to 0).
    """
    model_cycle = model.groupby("time.month").mean()
    ref_cycle = reference.groupby("time.month").mean()
    model_anom = model.groupby("time.month") - model_cycle
    ref_anom = reference.groupby("time.month") - ref_cycle
    all_months = list(range(1, 13))
    return {
        "cycle_corr": float(xr.corr(model_cycle, ref_cycle)),
        "cycle_rmse": float(np.sqrt(((model_cycle - ref_cycle) ** 2).mean())),
        "cycle_amplitude": float(model_cycle.max() - model_cycle.min()),
        "cycle_amplitude_ref": float(ref_cycle.max() - ref_cycle.min()),
        "interannual_std": float(yearly_means(model, all_months).std(ddof=1)),
        "interannual_std_ref": float(yearly_means(reference, all_months).std(ddof=1)),
        "anomaly_corr": float(xr.corr(model_anom, ref_anom)),
    }


def welch_change(historical: np.ndarray, future: np.ndarray) -> dict:
    """Future minus historical mean of yearly values, with a 95 % interval.

    The interval comes from a Welch t-test on yearly values, so it measures
    year-to-year noise within one simulation. It does not include model or
    scenario uncertainty, nor slower decadal variability.
    """
    test = stats.ttest_ind(future, historical, equal_var=False)
    interval = test.confidence_interval(0.95)
    change = future.mean() - historical.mean()
    return {
        "historical": historical.mean(), "future": future.mean(),
        "change": change, "change_pct": 100 * change / historical.mean(),
        "ci_low": interval.low, "ci_high": interval.high, "p_value": test.pvalue,
    }


def change_scores(historical: xr.DataArray, future: xr.DataArray, months: list) -> dict:
    """Change of a regional-mean monthly series over the given calendar months."""
    return welch_change(yearly_means(historical, months).values, yearly_means(future, months).values)


def ensemble_summary(changes: pd.Series) -> dict:
    """Mean, spread and sign agreement of the changes from several models."""
    mean = changes.mean()
    return {
        "mean": mean, "std": changes.std(ddof=1),
        "iqr": changes.quantile(0.75) - changes.quantile(0.25),
        "min": changes.min(), "max": changes.max(),
        "models_agreeing_on_sign": int((np.sign(changes) == np.sign(mean)).sum()),
        "n_models": len(changes),
    }
