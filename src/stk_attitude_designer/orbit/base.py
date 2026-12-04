"""Orbit propagation abstraction and common state finalization."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timedelta

import numpy as np
from numpy.typing import NDArray

from ..domain.orbit import OrbitStateSeries, require_utc
from ..geometry.frames import construct_vvlh_frame, teme_to_ecef
from ..geometry.wgs84 import ecef_to_geodetic
from .time_utils import datetime_to_julian_split


def validate_times(times_s: NDArray[np.float64]) -> NDArray[np.float64]:
    times = np.asarray(times_s, dtype=np.float64)
    if times.ndim != 1 or len(times) == 0 or not np.all(np.isfinite(times)):
        raise ValueError("Propagation times must be a non-empty finite 1D array")
    if len(times) > 1 and not np.all(np.diff(times) > 0):
        raise ValueError("Propagation times must be strictly increasing")
    return times


class OrbitPropagator(ABC):
    @abstractmethod
    def propagate(self, times_s: NDArray[np.float64], epoch_utc: datetime) -> OrbitStateSeries:
        """Propagate relative seconds, with exactly t=0 mapped to epoch_utc."""

    @staticmethod
    def _finish(
        times_s: NDArray[np.float64],
        epoch_utc: datetime,
        r_teme_m: NDArray[np.float64],
        v_teme_m_s: NDArray[np.float64],
    ) -> OrbitStateSeries:
        times = validate_times(times_s)
        epoch = require_utc(epoch_utc, "scenario epoch")
        n = len(times)
        r_teme = np.asarray(r_teme_m, dtype=np.float64)
        v_teme = np.asarray(v_teme_m_s, dtype=np.float64)
        if r_teme.shape != (n, 3) or v_teme.shape != (n, 3):
            raise ValueError("Propagated TEME state must have shape (N, 3)")
        timestamps = tuple(epoch + timedelta(seconds=float(t)) for t in times)
        r_ecef = np.empty_like(r_teme)
        v_ecef = np.empty_like(v_teme)
        lat = np.empty(n)
        lon = np.empty(n)
        alt = np.empty(n)
        frames = np.empty((n, 3, 3))
        for index, timestamp in enumerate(timestamps):
            jd, fraction = datetime_to_julian_split(timestamp)
            r_ecef[index], v_ecef[index] = teme_to_ecef(r_teme[index], v_teme[index], jd, fraction)
            latitude, longitude, altitude = ecef_to_geodetic(r_ecef[index])
            lat[index] = np.rad2deg(latitude)
            lon[index] = (np.rad2deg(longitude) + 180.0) % 360.0 - 180.0
            alt[index] = altitude
            frames[index] = construct_vvlh_frame(r_ecef[index], v_ecef[index]).r_ecef_to_vvlh
        return OrbitStateSeries(
            times, timestamps, r_teme, v_teme, r_ecef, v_ecef, lat, lon, alt, frames
        )
