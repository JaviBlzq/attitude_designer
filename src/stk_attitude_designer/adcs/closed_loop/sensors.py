"""Configurable spacecraft AOCS sensor models with deterministic seeded RNG."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from .types import (
    ARCSEC_PER_RAD,
    ReferenceState,
    SensorMeasurement,
    TruthState,
    quat_from_rotvec,
    quat_multiply,
    quat_normalize,
    quat_rotate_ref_to_body,
)


def _orthonormal_basis_from_axis(axis: NDArray[np.float64]) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Return a right-handed orthonormal triad ``(u, v, z_hat)`` with ``z_hat = unit(axis)``."""
    z_hat = np.asarray(axis, dtype=float).reshape(3)
    norm = float(np.linalg.norm(z_hat))
    if norm < 1e-12:
        raise ValueError("Sensor boresight axis cannot be zero")
    z_hat = z_hat / norm
    ref = np.array([1.0, 0.0, 0.0], dtype=float) if abs(z_hat[0]) < 0.9 else np.array([0.0, 1.0, 0.0], dtype=float)
    u = np.cross(ref, z_hat)
    u = u / float(np.linalg.norm(u))
    v = np.cross(z_hat, u)
    return u, v, z_hat


def _angle_between_rad(a: NDArray[np.float64], b: NDArray[np.float64]) -> float:
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na < 1e-15 or nb < 1e-15:
        return math.pi
    cos_val = float(np.clip(np.dot(a, b) / (na * nb), -1.0, 1.0))
    return math.acos(cos_val)


@dataclass
class StarTrackerModel:
    """Star tracker sensor with anisotropic NEA, update rate, latency, and blinding masks."""

    nea_cross_boresight_arcsec: float = 5.0
    nea_roll_arcsec: float = 30.0
    boresight_body: tuple[float, float, float] = (0.0, 0.0, 1.0)
    update_rate_hz: float = 5.0
    latency_s: float = 0.0
    sun_exclusion_deg: float = 35.0
    earth_exclusion_deg: float = 25.0
    max_rate_deg_s: float = 3.0
    enabled: bool = True
    force_blinded: bool = False

    _last_sample_time: float | None = field(default=None, init=False, repr=False)
    _queue: deque[tuple[float, NDArray[np.float64]]] = field(
        default_factory=deque, init=False, repr=False
    )

    def reset(self) -> None:
        self._last_sample_time = None
        self._queue.clear()

    @property
    def sigma_cross_rad(self) -> float:
        return self.nea_cross_boresight_arcsec / ARCSEC_PER_RAD

    @property
    def sigma_roll_rad(self) -> float:
        return self.nea_roll_arcsec / ARCSEC_PER_RAD

    def is_blinded(self, truth: TruthState, ref: ReferenceState) -> bool:
        """Check Sun keep-out, Earth/nadir keep-out, rate blinding, and manual override."""
        if self.force_blinded:
            return True
        rate_deg_s = math.degrees(float(np.linalg.norm(truth.omega_body_rad_s)))
        if rate_deg_s > self.max_rate_deg_s:
            return True
        boresight = np.asarray(self.boresight_body, dtype=float)
        if not ref.in_eclipse:
            sun_body = quat_rotate_ref_to_body(truth.q_body_to_ref, ref.sun_dir_ref)
            if math.degrees(_angle_between_rad(boresight, sun_body)) < self.sun_exclusion_deg:
                return True
        nadir_body = quat_rotate_ref_to_body(truth.q_body_to_ref, ref.nadir_dir_ref)
        return math.degrees(_angle_between_rad(boresight, nadir_body)) < self.earth_exclusion_deg

    def measure(
        self,
        time_s: float,
        truth: TruthState,
        ref: ReferenceState,
        rng: np.random.Generator,
    ) -> tuple[NDArray[np.float64] | None, bool, bool]:
        """Sample the star tracker, returning ``(q_meas, valid, blinded)``."""
        if not self.enabled:
            return None, False, False

        blinded = self.is_blinded(truth, ref)
        period = (1.0 / self.update_rate_hz) if self.update_rate_hz > 0.0 else 0.0
        due = self._last_sample_time is None or (time_s - self._last_sample_time) >= (period - 1e-12)

        if due:
            self._last_sample_time = time_s
            if not blinded:
                u, v, z_hat = _orthonormal_basis_from_axis(np.asarray(self.boresight_body, dtype=float))
                noise_u = float(rng.normal(0.0, self.sigma_cross_rad))
                noise_v = float(rng.normal(0.0, self.sigma_cross_rad))
                noise_z = float(rng.normal(0.0, self.sigma_roll_rad))
                delta_theta_body = noise_u * u + noise_v * v + noise_z * z_hat
                q_noisy = quat_normalize(
                    quat_multiply(truth.q_body_to_ref, quat_from_rotvec(delta_theta_body)),
                    canonical=True,
                )
                self._queue.append((time_s + max(0.0, self.latency_s), q_noisy))

        delivered: NDArray[np.float64] | None = None
        while self._queue and self._queue[0][0] <= time_s + 1e-12:
            _, delivered = self._queue.popleft()

        if delivered is not None:
            return delivered, True, blinded
        return None, False, blinded


@dataclass
class GyroIMUModel:
    """3-axis rate gyroscope model with ARW, RRW, bias instability, and initial bias."""

    arw_deg_sqrt_hr: float = 0.05
    rrw_deg_hr_sqrt_hr: float = 0.01
    bias_instability_deg_hr: float = 0.1
    bias_corr_time_s: float = 3600.0
    initial_bias_deg_hr: tuple[float, float, float] = (0.5, -0.3, 0.2)
    initial_bias_rad_s: tuple[float, float, float] | None = None
    scale_factor_ppm: float = 0.0
    enabled: bool = True

    _rrw_bias_rad_s: NDArray[np.float64] = field(init=False, repr=False)
    _gm_bias_rad_s: NDArray[np.float64] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        if self.initial_bias_rad_s is not None:
            self._rrw_bias_rad_s = np.asarray(self.initial_bias_rad_s, dtype=float).reshape(3).copy()
        else:
            self._rrw_bias_rad_s = np.deg2rad(np.asarray(self.initial_bias_deg_hr, dtype=float)) / 3600.0
        self._gm_bias_rad_s = np.zeros(3, dtype=float)

    @property
    def sigma_v_rad_sqrt_s(self) -> float:
        """Continuous-time ARW noise density ``sigma_v`` in rad / sqrt(s)."""
        return math.radians(self.arw_deg_sqrt_hr) / 60.0

    @property
    def sigma_u_rad_s_sqrt_s(self) -> float:
        """Continuous-time RRW noise density ``sigma_u`` in rad / s^(3/2)."""
        return math.radians(self.rrw_deg_hr_sqrt_hr) / (3600.0 * 60.0)

    @property
    def bias_instability_rad_s(self) -> float:
        return math.radians(self.bias_instability_deg_hr) / 3600.0

    @property
    def true_bias_rad_s(self) -> NDArray[np.float64]:
        """Current total true gyro bias in rad/s."""
        return (self._rrw_bias_rad_s + self._gm_bias_rad_s).copy()

    def step_and_measure(
        self,
        dt_s: float,
        omega_true_rad_s: NDArray[np.float64],
        rng: np.random.Generator,
    ) -> NDArray[np.float64]:
        """Advance bias stochastic states over ``dt_s`` and return noisy rate measurement."""
        omega = np.asarray(omega_true_rad_s, dtype=float).reshape(3)
        if not self.enabled:
            return np.zeros(3, dtype=float)

        if dt_s > 0.0:
            if self.sigma_u_rad_s_sqrt_s > 0.0:
                self._rrw_bias_rad_s = self._rrw_bias_rad_s + (
                    self.sigma_u_rad_s_sqrt_s * math.sqrt(dt_s) * rng.normal(size=3)
                )
            if self.bias_instability_rad_s > 0.0 and self.bias_corr_time_s > 0.0:
                phi = math.exp(-dt_s / self.bias_corr_time_s)
                gm_sigma = self.bias_instability_rad_s * math.sqrt(max(0.0, 1.0 - phi * phi))
                self._gm_bias_rad_s = phi * self._gm_bias_rad_s + gm_sigma * rng.normal(size=3)

        dt_eff = dt_s if dt_s > 1e-6 else 0.1
        arw_noise = (self.sigma_v_rad_sqrt_s / math.sqrt(dt_eff)) * rng.normal(size=3)
        scale = 1.0 + self.scale_factor_ppm * 1e-6
        return scale * omega + self.true_bias_rad_s + arw_noise


@dataclass
class SunSensorModel:
    """Coarse/fine Sun sensor with FOV cone, eclipse dropout, and angular noise."""

    fov_half_angle_deg: float = 60.0
    boresight_body: tuple[float, float, float] = (1.0, 0.0, 0.0)
    noise_deg: float = 0.2
    update_rate_hz: float = 5.0
    full_sky_coverage: bool = False
    enabled: bool = True

    _last_sample_time: float | None = field(default=None, init=False, repr=False)

    def reset(self) -> None:
        self._last_sample_time = None

    @property
    def sigma_rad(self) -> float:
        return math.radians(self.noise_deg)

    def measure(
        self,
        time_s: float,
        truth: TruthState,
        ref: ReferenceState,
        rng: np.random.Generator,
    ) -> tuple[NDArray[np.float64] | None, bool]:
        """Return ``(sun_unit_body, valid)`` accounting for eclipse and FOV."""
        if not self.enabled or ref.in_eclipse:
            return None, False

        period = (1.0 / self.update_rate_hz) if self.update_rate_hz > 0.0 else 0.0
        if self._last_sample_time is not None and (time_s - self._last_sample_time) < (period - 1e-12):
            return None, False
        self._last_sample_time = time_s

        sun_body = quat_rotate_ref_to_body(truth.q_body_to_ref, ref.sun_dir_ref)
        sun_norm = float(np.linalg.norm(sun_body))
        if sun_norm < 1e-12:
            return None, False
        sun_body = sun_body / sun_norm

        if not self.full_sky_coverage:
            boresight = np.asarray(self.boresight_body, dtype=float)
            if math.degrees(_angle_between_rad(boresight, sun_body)) > self.fov_half_angle_deg:
                return None, False

        u, v, _ = _orthonormal_basis_from_axis(sun_body)
        delta_rot = float(rng.normal(0.0, self.sigma_rad)) * u + float(rng.normal(0.0, self.sigma_rad)) * v
        # First-order exact small rotation on the unit sphere
        noisy = sun_body + np.cross(delta_rot, sun_body)
        noisy = noisy / float(np.linalg.norm(noisy))
        return noisy, True


@dataclass
class MagnetometerModel:
    """3-axis fluxgate magnetometer with constant bias and Gaussian measurement noise."""

    noise_nT: float = 50.0
    bias_nT: tuple[float, float, float] = (0.0, 0.0, 0.0)
    update_rate_hz: float = 10.0
    enabled: bool = True

    _last_sample_time: float | None = field(default=None, init=False, repr=False)

    def reset(self) -> None:
        self._last_sample_time = None

    @property
    def noise_T(self) -> float:
        return self.noise_nT * 1e-9

    @property
    def bias_T(self) -> NDArray[np.float64]:
        return np.asarray(self.bias_nT, dtype=float).reshape(3) * 1e-9

    def measure(
        self,
        time_s: float,
        truth: TruthState,
        ref: ReferenceState,
        rng: np.random.Generator,
    ) -> tuple[NDArray[np.float64] | None, bool]:
        """Return ``(b_body_meas_T, valid)`` in Tesla."""
        if not self.enabled:
            return None, False

        period = (1.0 / self.update_rate_hz) if self.update_rate_hz > 0.0 else 0.0
        if self._last_sample_time is not None and (time_s - self._last_sample_time) < (period - 1e-12):
            return None, False
        self._last_sample_time = time_s

        b_body = quat_rotate_ref_to_body(truth.q_body_to_ref, ref.b_field_ref_T)
        b_meas = b_body + self.bias_T + rng.normal(0.0, self.noise_T, size=3)
        return b_meas, True


@dataclass
class SensorSuite:
    """Deterministic seeded container combining all AOCS attitude sensors."""

    star_tracker: StarTrackerModel = field(default_factory=StarTrackerModel)
    gyro: GyroIMUModel = field(default_factory=GyroIMUModel)
    sun_sensor: SunSensorModel = field(default_factory=SunSensorModel)
    magnetometer: MagnetometerModel = field(default_factory=MagnetometerModel)
    seed: int = 42

    _rng: np.random.Generator = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._rng = np.random.default_rng(self.seed)

    def reset(self, seed: int | None = None) -> None:
        if seed is not None:
            self.seed = seed
        self._rng = np.random.default_rng(self.seed)
        self.star_tracker.reset()
        self.gyro.reset()
        self.sun_sensor.reset()
        self.magnetometer.reset()

    def sample(
        self,
        time_s: float,
        dt_s: float,
        truth: TruthState,
        ref: ReferenceState,
    ) -> SensorMeasurement:
        """Generate a synchronized ``SensorMeasurement`` using the seeded RNG."""
        gyro_omega = self.gyro.step_and_measure(dt_s, truth.omega_body_rad_s, self._rng)
        st_q, st_valid, st_blinded = self.star_tracker.measure(time_s, truth, ref, self._rng)
        sun_body, sun_valid = self.sun_sensor.measure(time_s, truth, ref, self._rng)
        mag_body, mag_valid = self.magnetometer.measure(time_s, truth, ref, self._rng)
        return SensorMeasurement(
            time_s=time_s,
            gyro_omega_rad_s=gyro_omega,
            star_tracker_q=st_q,
            star_tracker_valid=st_valid,
            star_tracker_blinded=st_blinded,
            sun_body=sun_body,
            sun_valid=sun_valid,
            mag_body_T=mag_body,
            mag_valid=mag_valid,
        )
