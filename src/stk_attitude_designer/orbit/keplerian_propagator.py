"""Unperturbed two-body propagation for preliminary mission design."""

from __future__ import annotations

from datetime import datetime

import numpy as np
from numpy.typing import NDArray

from ..domain.orbit import KeplerianOrbitDefinition, OrbitStateSeries
from ..geometry.wgs84 import WGS84_MU
from .base import OrbitPropagator, validate_times


class KeplerianPropagator(OrbitPropagator):
    """Keplerian two-body propagation — preliminary (unperturbed).

    The inertial IJK axes are carried through the unified TEME-named interface as
    a documented TEME-like approximation. No precession, nutation, J2 or drag is
    modeled; the axes coincide with the scenario's input element reference axes.
    """

    def __init__(self, elements: KeplerianOrbitDefinition):
        self.elements = elements

    @property
    def mean_motion_rad_s(self) -> float:
        return float(np.sqrt(WGS84_MU / self.elements.semi_major_axis_m**3))

    @property
    def period_s(self) -> float:
        return float(2.0 * np.pi / self.mean_motion_rad_s)

    def _eccentric_anomaly(self, mean_anomaly: NDArray[np.float64]) -> NDArray[np.float64]:
        eccentricity = self.elements.eccentricity
        estimate = mean_anomaly + eccentricity * np.sin(mean_anomaly)
        for _ in range(50):
            correction = (estimate - eccentricity * np.sin(estimate) - mean_anomaly) / (
                1.0 - eccentricity * np.cos(estimate)
            )
            estimate -= correction
            if np.max(np.abs(correction)) < 1e-13:
                return estimate
        raise RuntimeError("Kepler equation failed to converge")

    def propagate(self, times_s: NDArray[np.float64], epoch_utc: datetime) -> OrbitStateSeries:
        times = validate_times(times_s)
        elements = self.elements
        mean = np.mod(
            np.deg2rad(elements.mean_anomaly_deg) + self.mean_motion_rad_s * times, 2.0 * np.pi
        )
        eccentric = self._eccentric_anomaly(mean)
        e = elements.eccentricity
        a = elements.semi_major_axis_m
        root = np.sqrt(1.0 - e * e)
        radius = a * (1.0 - e * np.cos(eccentric))
        r_pqw = np.column_stack(
            (
                a * (np.cos(eccentric) - e),
                a * root * np.sin(eccentric),
                np.zeros(len(times)),
            )
        )
        speed_scale = np.sqrt(WGS84_MU * a) / radius
        v_pqw = speed_scale[:, None] * np.column_stack(
            (-np.sin(eccentric), root * np.cos(eccentric), np.zeros(len(times)))
        )
        raan, inclination, argp = np.deg2rad(
            [elements.raan_deg, elements.inclination_deg, elements.arg_perigee_deg]
        )
        c_o, s_o = np.cos(raan), np.sin(raan)
        c_i, s_i = np.cos(inclination), np.sin(inclination)
        c_w, s_w = np.cos(argp), np.sin(argp)
        # Standard active PQW -> inertial IJK rotation Rz(Omega) Rx(i) Rz(omega).
        rotation = np.array(
            [
                [c_o * c_w - s_o * s_w * c_i, -c_o * s_w - s_o * c_w * c_i, s_o * s_i],
                [s_o * c_w + c_o * s_w * c_i, -s_o * s_w + c_o * c_w * c_i, -c_o * s_i],
                [s_w * s_i, c_w * s_i, c_i],
            ]
        )
        return self._finish(times, epoch_utc, r_pqw @ rotation.T, v_pqw @ rotation.T)
