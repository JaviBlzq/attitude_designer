"""UTC and split-Julian-date utilities with no local-time or IERS assumptions."""

from __future__ import annotations

from datetime import datetime
from typing import Tuple

import numpy as np
from numpy.typing import NDArray
from sgp4.api import jday

from ..domain.orbit import require_utc


def datetime_to_julian_split(value: datetime) -> Tuple[float, float]:
    """Return SGP4-compatible whole JD and fraction while preserving microseconds."""
    utc = require_utc(value)
    second = utc.second + utc.microsecond / 1e6
    jd, fraction = jday(utc.year, utc.month, utc.day, utc.hour, utc.minute, second)
    return float(jd), float(fraction)


def add_seconds_to_julian(
    jd: float, fraction: float, seconds: NDArray[np.float64]
) -> Tuple[NDArray[np.float64], NDArray[np.float64]]:
    offsets = np.asarray(seconds, dtype=np.float64) / 86400.0
    raw_fraction = fraction + offsets
    days = np.floor(raw_fraction)
    return np.full(offsets.shape, jd) + days, raw_fraction - days
