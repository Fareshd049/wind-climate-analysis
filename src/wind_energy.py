"""Wind-resource indicators at one point (Dogger Bank)."""

import numpy as np
import pandas as pd
from scipy import stats
from scipy.special import gamma

from src import config


def wind_speed(u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Speed from components. Apply it to hourly values BEFORE any time averaging."""
    return np.hypot(u, v)


def extrapolate_to_hub(speed_10m, height: float = config.HUB_HEIGHT_M, alpha: float = config.SHEAR_EXPONENT):
    """Power law V(z) = V(10 m) * (z / 10) ** alpha.

    alpha is fixed here. In reality it depends on atmospheric stability and sea state.
    """
    return speed_10m * (height / 10.0) ** alpha


def fit_weibull(speed: np.ndarray) -> tuple:
    """Maximum-likelihood Weibull fit: shape k (regularity), scale c (m/s)."""
    k, _, c = stats.weibull_min.fit(speed, floc=0)  # location fixed at 0: two parameters
    return float(k), float(c)


def power_density(speed: np.ndarray, rho: float = config.AIR_DENSITY) -> float:
    """Mean power in the wind, 0.5 * rho * E[V^3], in W per m2 of swept area.

    E[V^3] is the mean of the cubes, always larger than the cube of the mean.
    This is the energy available in the wind, not electricity produced.
    """
    return float(0.5 * rho * np.mean(np.asarray(speed, dtype="float64") ** 3))


def weibull_power_density(k: float, c: float, rho: float = config.AIR_DENSITY) -> float:
    """Power density implied by a Weibull law: 0.5 * rho * c^3 * Gamma(1 + 3/k)."""
    return float(0.5 * rho * c**3 * gamma(1 + 3 / k))


def low_wind_episodes(speed: pd.Series, threshold: float = config.LOW_WIND_THRESHOLD,
                      min_length: int = config.LOW_WIND_MIN_DAYS) -> pd.DataFrame:
    """Runs of at least `min_length` consecutive steps below the threshold."""
    below = speed < threshold
    run_id = (below != below.shift()).cumsum()
    runs = [(run.index[0], len(run)) for _, run in speed[below].groupby(run_id[below])]
    episodes = pd.DataFrame(runs, columns=["start", "length"])
    return episodes[episodes["length"] >= min_length].reset_index(drop=True)


def resource_summary(speed: np.ndarray) -> dict:
    """Weibull parameters, percentiles and power density of one speed series.

    p50/p90/p99 are ordinary percentiles of wind speed (p90 is exceeded 10 % of
    the time). In energy-yield reports, "P90" usually means the opposite: the
    yield exceeded with 90 % probability.
    """
    k, c = fit_weibull(speed)
    p50, p90, p99 = np.percentile(speed, [50, 90, 99])
    measured, implied = power_density(speed), weibull_power_density(k, c)
    return {
        "mean": float(np.mean(speed)), "weibull_k": k, "weibull_c": c,
        "p50": p50, "p90": p90, "p99": p99, "wpd": measured,
        "wpd_weibull_error_pct": 100 * (implied / measured - 1),
    }
