"""Wind-resource functions on synthetic series (simulated, not climate data)."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make 'src' importable
from src import wind_energy as we  # noqa: E402


def test_weibull_fit_low_wind_runs_and_mean_of_speeds():
    # A known Weibull law is recovered, and its power density matches the formula.
    sample = 10 * np.random.default_rng(0).weibull(2.2, 50_000)
    k, c = we.fit_weibull(sample)
    assert (k, c) == pytest.approx((2.2, 10), rel=0.02)
    assert we.power_density(sample) == pytest.approx(we.weibull_power_density(2.2, 10), rel=0.03)

    # Only runs of 2+ days count; runs at both ends are kept; 5.0 is not below 5.
    speed = pd.Series([3, 3, 9, 4, 9, 4, 4, 4, 5.0, 2, 2.0], index=pd.date_range("2000-01-01", periods=11))
    assert we.low_wind_episodes(speed)["length"].tolist() == [2, 3, 2]

    # Opposite winds: mean speed is 10 m/s although the mean vector is zero.
    u, v = np.array([10.0, -10.0]), np.zeros(2)
    assert we.wind_speed(u, v).mean() == 10 and we.wind_speed(u.mean(), v.mean()) == 0
