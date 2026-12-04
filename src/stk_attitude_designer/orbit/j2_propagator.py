"""First-order secular and Cartesian numerical J2 propagation."""

from datetime import datetime
from typing import Literal

import numpy as np
from numpy.typing import NDArray
from scipy.integrate import solve_ivp

from ..domain.orbit import KeplerianOrbitDefinition, OrbitStateSeries, require_utc
from ..environment.atmosphere import relative_velocity_eci_m_s, rho_kg_m3
from ..geometry.wgs84 import WGS84_A, WGS84_MU, ecef_to_geodetic
from .base import validate_times
from .keplerian_propagator import KeplerianPropagator

EARTH_J2 = 1.08262982131e-3


class J2Propagator(KeplerianPropagator):
    """Use mean elements in secular mode and osculating elements in RK45 mode.

    The default zero area-to-mass ratio disables drag. Drag applies only in RK45 mode.
    Both modes use the same TEME-like inertial frame as KeplerianPropagator.
    """

    def __init__(
        self,
        elements: KeplerianOrbitDefinition,
        mode: Literal["secular", "rk45"] = "secular",
        *,
        cd: float = 2.2,
        area_to_mass_m2_kg: float = 0.0,
        f107: float = 150.0,
    ):
        super().__init__(elements)
        if mode not in ("secular", "rk45"):
            raise ValueError("J2 propagation mode must be secular or rk45")
        if (
            not np.all(np.isfinite([cd, area_to_mass_m2_kg, f107]))
            or min(cd, area_to_mass_m2_kg) < 0
            or f107 <= 0
        ):
            raise ValueError("Drag parameters must be finite with nonnegative Cd and area-to-mass")
        self.mode = mode
        self.cd_area_to_mass = cd * area_to_mass_m2_kg
        self.f107 = f107

    @property
    def secular_rates_rad_s(self) -> tuple[float, float, float]:
        """Return first-order RAAN, argument of perigee and mean anomaly rates."""
        e = self.elements.eccentricity
        semilatus = self.elements.semi_major_axis_m * (1.0 - e**2)
        cosine = np.cos(np.deg2rad(self.elements.inclination_deg))
        n = self.mean_motion_rad_s
        factor = 0.75 * n * EARTH_J2 * (WGS84_A / semilatus) ** 2
        return (
            -2.0 * factor * cosine,
            factor * (5.0 * cosine**2 - 1.0),
            n + factor * np.sqrt(1.0 - e**2) * (3.0 * cosine**2 - 1.0),
        )

    def _secular_state(self, times: NDArray[np.float64]) -> NDArray[np.float64]:
        elements = self.elements
        initial = np.deg2rad(
            [
                elements.raan_deg,
                elements.arg_perigee_deg,
                elements.mean_anomaly_deg,
            ]
        )
        raan, argp, mean = (initial + times[:, None] * self.secular_rates_rad_s).T
        eccentric = self._eccentric_anomaly(np.mod(mean, 2.0 * np.pi))
        e = elements.eccentricity
        a = elements.semi_major_axis_m
        inclination = np.deg2rad(elements.inclination_deg)
        node = np.column_stack((np.cos(raan), np.sin(raan), np.zeros_like(raan)))
        transverse = np.column_stack(
            (
                -np.sin(raan) * np.cos(inclination),
                np.cos(raan) * np.cos(inclination),
                np.full_like(raan, np.sin(inclination)),
            )
        )
        p = np.cos(argp)[:, None] * node + np.sin(argp)[:, None] * transverse
        q = -np.sin(argp)[:, None] * node + np.cos(argp)[:, None] * transverse
        x = (np.cos(eccentric) - e)[:, None]
        y = (np.sqrt(1.0 - e**2) * np.sin(eccentric))[:, None]
        radius = a * (1.0 - e * np.cos(eccentric))
        velocity = (np.sqrt(WGS84_MU * a) / radius)[:, None] * (
            -np.sin(eccentric)[:, None] * p + (np.sqrt(1.0 - e**2) * np.cos(eccentric))[:, None] * q
        )
        return np.column_stack((a * (x * p + y * q), velocity))

    def _derivative(self, time_s: float, state: NDArray[np.float64]) -> NDArray[np.float64]:
        position, velocity = state[:3], state[3:]
        radius = np.linalg.norm(position)
        z_ratio_squared = (position[2] / radius) ** 2
        central = -WGS84_MU / radius**3
        j2 = -1.5 * central * EARTH_J2 * (WGS84_A / radius) ** 2
        acceleration = position * (central + j2 * (5.0 * z_ratio_squared - np.array([1, 1, 3])))
        if self.cd_area_to_mass:
            # Geodetic altitude is invariant under rotation around the Earth's spin axis.
            _, _, altitude = ecef_to_geodetic(position)
            relative = relative_velocity_eci_m_s(position, velocity)
            acceleration -= (
                0.5
                * rho_kg_m3(altitude / 1000.0, self.f107)
                * self.cd_area_to_mass
                * np.linalg.norm(relative)
                * relative
            )
        return np.concatenate((velocity, acceleration))

    def propagate(self, times_s: NDArray[np.float64], epoch_utc: datetime) -> OrbitStateSeries:
        times = validate_times(times_s)
        epoch = require_utc(epoch_utc, "scenario epoch")
        if self.mode == "secular":
            states = self._secular_state(times)
        else:
            initial = self._secular_state(np.array([0.0]))[0]
            states = np.empty((len(times), 6))
            states[times == 0.0] = initial
            for indices in (np.flatnonzero(times < 0.0)[::-1], np.flatnonzero(times > 0.0)):
                if indices.size == 0:
                    continue
                evaluation_times = times[indices]
                solution = solve_ivp(
                    self._derivative,
                    (0.0, evaluation_times[-1]),
                    initial,
                    method="RK45",
                    t_eval=evaluation_times,
                    rtol=1e-10,
                    atol=1e-8,
                )
                if not solution.success:
                    raise RuntimeError(f"J2 integration failed: {solution.message}")
                states[indices] = solution.y.T
        return self._finish(times, epoch, states[:, :3], states[:, 3:])
