"""Core data structures and quaternion utilities for closed-loop 6-DOF AOCS."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

ARCSEC_PER_RAD = 180.0 * 3600.0 / math.pi


# ---------------------------------------------------------------------------
# Scalar-last [qx, qy, qz, qw] body-to-reference quaternion utilities
# Convention matches stk_attitude_designer.engine.rotations & SciPy Rotation:
#   v_ref  = R_body_to_ref @ v_body
#   v_body = R_body_to_ref.T @ v_ref
#   q_dot  = 0.5 * (q_body_to_ref (x) [omega_body, 0])
# ---------------------------------------------------------------------------


def skew(v: NDArray[np.float64]) -> NDArray[np.float64]:
    """Return the 3x3 skew-symmetric cross-product matrix ``[v]_x``."""
    x, y, z = float(v[0]), float(v[1]), float(v[2])
    return np.array(
        [
            [0.0, -z, y],
            [z, 0.0, -x],
            [-y, x, 0.0],
        ],
        dtype=float,
    )


def quat_normalize(q: NDArray[np.float64], canonical: bool = False) -> NDArray[np.float64]:
    """Normalize a scalar-last quaternion ``[qx, qy, qz, qw]``."""
    arr = np.asarray(q, dtype=float).reshape(4)
    norm = float(np.linalg.norm(arr))
    if norm < 1e-15 or not np.isfinite(norm):
        raise ValueError("Cannot normalize zero or non-finite quaternion")
    out = arr / norm
    if canonical and out[3] < 0.0:
        out = -out
    return out


def quat_conjugate(q: NDArray[np.float64]) -> NDArray[np.float64]:
    """Return the conjugate (inverse for unit quaternion) ``[-qv, qw]``."""
    arr = np.asarray(q, dtype=float).reshape(4)
    return np.array([-arr[0], -arr[1], -arr[2], arr[3]], dtype=float)


def quat_multiply(p: NDArray[np.float64], r: NDArray[np.float64]) -> NDArray[np.float64]:
    """Hamilton product ``p (x) r`` for scalar-last quaternions.

    Satisfies ``quat_to_dcm(quat_multiply(p, r)) == quat_to_dcm(p) @ quat_to_dcm(r)``.
    """
    px, py, pz, pw = float(p[0]), float(p[1]), float(p[2]), float(p[3])
    rx, ry, rz, rw = float(r[0]), float(r[1]), float(r[2]), float(r[3])
    return np.array(
        [
            pw * rx + px * rw + py * rz - pz * ry,
            pw * ry - px * rz + py * rw + pz * rx,
            pw * rz + px * ry - py * rx + pz * rw,
            pw * rw - px * rx - py * ry - pz * rz,
        ],
        dtype=float,
    )


def quat_to_dcm(q: NDArray[np.float64]) -> NDArray[np.float64]:
    """Convert scalar-last ``q_body_to_ref`` into 3x3 DCM ``R_body_to_ref``."""
    x, y, z, w = quat_normalize(q)
    xx, yy, zz = x * x, y * y, z * z
    xy, xz, yz = x * y, x * z, y * z
    wx, wy, wz = w * x, w * y, w * z
    return np.array(
        [
            [1.0 - 2.0 * (yy + zz), 2.0 * (xy - wz), 2.0 * (xz + wy)],
            [2.0 * (xy + wz), 1.0 - 2.0 * (xx + zz), 2.0 * (yz - wx)],
            [2.0 * (xz - wy), 2.0 * (yz + wx), 1.0 - 2.0 * (xx + yy)],
        ],
        dtype=float,
    )


def dcm_to_quat(dcm: NDArray[np.float64]) -> NDArray[np.float64]:
    """Convert a 3x3 proper rotation matrix ``R_body_to_ref`` to scalar-last quaternion.

    Uses Shepperd's numerically stable method.
    """
    m = np.asarray(dcm, dtype=float)
    if m.shape != (3, 3):
        raise ValueError("DCM must be a 3x3 matrix")
    tr = float(np.trace(m))
    if tr > 0.0:
        s = 2.0 * math.sqrt(tr + 1.0)
        w = 0.25 * s
        x = (m[2, 1] - m[1, 2]) / s
        y = (m[0, 2] - m[2, 0]) / s
        z = (m[1, 0] - m[0, 1]) / s
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = 2.0 * math.sqrt(max(1e-16, 1.0 + m[0, 0] - m[1, 1] - m[2, 2]))
        w = (m[2, 1] - m[1, 2]) / s
        x = 0.25 * s
        y = (m[0, 1] + m[1, 0]) / s
        z = (m[0, 2] + m[2, 0]) / s
    elif m[1, 1] > m[2, 2]:
        s = 2.0 * math.sqrt(max(1e-16, 1.0 + m[1, 1] - m[0, 0] - m[2, 2]))
        w = (m[0, 2] - m[2, 0]) / s
        x = (m[0, 1] + m[1, 0]) / s
        y = 0.25 * s
        z = (m[1, 2] + m[2, 1]) / s
    else:
        s = 2.0 * math.sqrt(max(1e-16, 1.0 + m[2, 2] - m[0, 0] - m[1, 1]))
        w = (m[1, 0] - m[0, 1]) / s
        x = (m[0, 2] + m[2, 0]) / s
        y = (m[1, 2] + m[2, 1]) / s
        z = 0.25 * s
    return quat_normalize(np.array([x, y, z, w], dtype=float), canonical=True)


def quat_from_rotvec(rotvec: NDArray[np.float64]) -> NDArray[np.float64]:
    """Convert a 3-element rotation vector (radians) to a scalar-last quaternion."""
    vec = np.asarray(rotvec, dtype=float).reshape(3)
    angle = float(np.linalg.norm(vec))
    half = 0.5 * angle
    if angle < 1e-8:
        # sin(half) / angle = 0.5 - angle^2 / 48
        scale = 0.5 - (angle * angle) / 48.0
        w = 1.0 - (angle * angle) / 8.0
    else:
        scale = math.sin(half) / angle
        w = math.cos(half)
    return quat_normalize(np.array([vec[0] * scale, vec[1] * scale, vec[2] * scale, w]))


def rotvec_from_quat(q: NDArray[np.float64]) -> NDArray[np.float64]:
    """Convert a scalar-last quaternion to its shortest-path rotation vector (radians)."""
    qn = quat_normalize(q, canonical=True)
    qv = qn[:3]
    qw = float(qn[3])
    v_norm = float(np.linalg.norm(qv))
    if v_norm < 1e-10:
        return 2.0 * qv
    angle = 2.0 * math.atan2(v_norm, qw)
    return (angle / v_norm) * qv


def quat_error_body(
    q_current: NDArray[np.float64], q_target: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Return shortest-path body-frame attitude error vector (rad).

    Defined via ``q_err = q_target^* (x) q_current`` so ``q_current = q_target (x) q_err``.
    A positive component means the current body frame is rotated positively relative
    to the target body frame, so negative feedback torque reduces the error.
    """
    q_err = quat_multiply(quat_conjugate(q_target), q_current)
    return rotvec_from_quat(q_err)


def quat_error_angle_rad(
    q_a: NDArray[np.float64], q_b: NDArray[np.float64]
) -> float:
    """Return the principal rotation angle in radians between two quaternions."""
    qa = quat_normalize(q_a)
    qb = quat_normalize(q_b)
    dot = min(1.0, abs(float(np.dot(qa, qb))))
    return 2.0 * math.acos(dot)


def quat_slerp(
    q0: NDArray[np.float64], q1: NDArray[np.float64], alpha: float
) -> NDArray[np.float64]:
    """Spherical linear interpolation between two scalar-last quaternions."""
    a = quat_normalize(q0)
    b = quat_normalize(q1)
    dot = float(np.dot(a, b))
    if dot < 0.0:
        b = -b
        dot = -dot
    if dot > 0.999995:
        return quat_normalize((1.0 - alpha) * a + alpha * b)
    theta = math.acos(min(1.0, dot))
    sin_theta = math.sin(theta)
    w0 = math.sin((1.0 - alpha) * theta) / sin_theta
    w1 = math.sin(alpha * theta) / sin_theta
    return quat_normalize(w0 * a + w1 * b)


def quat_rotate_body_to_ref(
    q_body_to_ref: NDArray[np.float64], v_body: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Transform a vector from body frame to reference frame."""
    return quat_to_dcm(q_body_to_ref) @ np.asarray(v_body, dtype=float).reshape(3)


def quat_rotate_ref_to_body(
    q_body_to_ref: NDArray[np.float64], v_ref: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Transform a vector from reference frame to body frame."""
    return quat_to_dcm(q_body_to_ref).T @ np.asarray(v_ref, dtype=float).reshape(3)


# ---------------------------------------------------------------------------
# Closed-loop AOCS data structures
# ---------------------------------------------------------------------------


@dataclass
class ReferenceState:
    """Reference attitude, environment vectors, and spacecraft context at time ``t``."""

    time_s: float
    q_target_body_to_ref: NDArray[np.float64] = field(
        default_factory=lambda: np.array([0.0, 0.0, 0.0, 1.0], dtype=float)
    )
    omega_target_body_rad_s: NDArray[np.float64] = field(
        default_factory=lambda: np.zeros(3, dtype=float)
    )
    alpha_target_body_rad_s2: NDArray[np.float64] = field(
        default_factory=lambda: np.zeros(3, dtype=float)
    )
    b_field_ref_T: NDArray[np.float64] = field(
        default_factory=lambda: np.array([2.5e-5, 0.0, 3.5e-5], dtype=float)
    )
    sun_dir_ref: NDArray[np.float64] = field(
        default_factory=lambda: np.array([1.0, 0.0, 0.0], dtype=float)
    )
    nadir_dir_ref: NDArray[np.float64] = field(
        default_factory=lambda: np.array([0.0, 0.0, -1.0], dtype=float)
    )
    in_eclipse: bool = False
    external_torque_body_Nm: NDArray[np.float64] = field(
        default_factory=lambda: np.zeros(3, dtype=float)
    )
    battery_soc: float = 1.0

    def __post_init__(self) -> None:
        self.q_target_body_to_ref = quat_normalize(self.q_target_body_to_ref)
        self.omega_target_body_rad_s = np.asarray(self.omega_target_body_rad_s, dtype=float).reshape(
            3
        )
        self.alpha_target_body_rad_s2 = np.asarray(
            self.alpha_target_body_rad_s2, dtype=float
        ).reshape(3)
        self.b_field_ref_T = np.asarray(self.b_field_ref_T, dtype=float).reshape(3)
        sun = np.asarray(self.sun_dir_ref, dtype=float).reshape(3)
        sun_norm = float(np.linalg.norm(sun))
        self.sun_dir_ref = sun / sun_norm if sun_norm > 1e-12 else np.array([1.0, 0.0, 0.0])
        nadir = np.asarray(self.nadir_dir_ref, dtype=float).reshape(3)
        nadir_norm = float(np.linalg.norm(nadir))
        self.nadir_dir_ref = nadir / nadir_norm if nadir_norm > 1e-12 else np.array([0.0, 0.0, -1.0])
        self.external_torque_body_Nm = np.asarray(
            self.external_torque_body_Nm, dtype=float
        ).reshape(3)


@dataclass
class TruthState:
    """True rigid-body, wheel-momentum, propellant, and mode state."""

    q_body_to_ref: NDArray[np.float64]
    omega_body_rad_s: NDArray[np.float64]
    wheel_momentum_Nms: NDArray[np.float64]
    propellant_kg: float = 1.0
    mode: str = "FINE_NADIR"

    def __post_init__(self) -> None:
        self.q_body_to_ref = quat_normalize(self.q_body_to_ref)
        self.omega_body_rad_s = np.asarray(self.omega_body_rad_s, dtype=float).reshape(3)
        self.wheel_momentum_Nms = np.asarray(self.wheel_momentum_Nms, dtype=float).reshape(-1)
        self.propellant_kg = float(self.propellant_kg)
        self.mode = str(self.mode.value) if hasattr(self.mode, "value") else str(self.mode)


@dataclass
class EstimatedState:
    """Onboard attitude/rate/gyro-bias estimate and error covariance diagonal."""

    q_est: NDArray[np.float64]
    omega_est: NDArray[np.float64]
    gyro_bias_rad_s: NDArray[np.float64]
    cov_diag: NDArray[np.float64]

    def __post_init__(self) -> None:
        self.q_est = quat_normalize(self.q_est)
        self.omega_est = np.asarray(self.omega_est, dtype=float).reshape(3)
        self.gyro_bias_rad_s = np.asarray(self.gyro_bias_rad_s, dtype=float).reshape(3)
        self.cov_diag = np.asarray(self.cov_diag, dtype=float).reshape(6)


@dataclass
class SensorMeasurement:
    """Aggregated sensor measurements at one sampling instant."""

    time_s: float
    gyro_omega_rad_s: NDArray[np.float64]
    star_tracker_q: NDArray[np.float64] | None = None
    star_tracker_valid: bool = False
    star_tracker_blinded: bool = False
    sun_body: NDArray[np.float64] | None = None
    sun_valid: bool = False
    mag_body_T: NDArray[np.float64] | None = None
    mag_valid: bool = False


@dataclass
class ClosedLoopConfig:
    """Configuration for the closed-loop 6-DOF AOCS simulation."""

    inertia_kgm2: NDArray[np.float64] = field(
        default_factory=lambda: np.diag([12.0, 15.0, 10.0]).astype(float)
    )
    dt_sim_s: float = 0.1
    seed: int = 42
    initial_mode: str = "FINE_NADIR"
    use_mode_machine: bool = True
    use_estimator: bool = True
    enable_control: bool = True
    enable_mtq_unloading: bool = True
    enable_rcs: bool = False
    bdot_gain_k: float = 1.0e7
    unload_gain_k: float = 0.05
    slew_wn_rad_s: float = 0.25
    slew_damping: float = 0.85
    slew_max_rate_rad_s: float = math.radians(2.0)
    fine_controller_type: str = "lqr"
    fine_wn_rad_s: float = 0.45
    fine_damping: float = 0.90
    fine_ki_scale: float = 0.02
    sun_pointing_body_axis: tuple[float, float, float] = (1.0, 0.0, 0.0)
    rpe_window_s: float = 10.0

    def __post_init__(self) -> None:
        self.inertia_kgm2 = np.asarray(self.inertia_kgm2, dtype=float)
        if self.inertia_kgm2.shape != (3, 3):
            raise ValueError("inertia_kgm2 must be a 3x3 matrix")
        if self.dt_sim_s <= 0.0:
            raise ValueError("dt_sim_s must be positive")
        if self.rpe_window_s < 0.0:
            raise ValueError("rpe_window_s must be non-negative")


@dataclass
class ClosedLoopResult:
    """Time-series outputs and ECSS pointing performance metrics."""

    time_s: NDArray[np.float64]
    q_true: NDArray[np.float64]
    omega_true_rad_s: NDArray[np.float64]
    q_est: NDArray[np.float64]
    omega_est_rad_s: NDArray[np.float64]
    gyro_bias_est_rad_s: NDArray[np.float64]
    cov_diag: NDArray[np.float64]
    q_target: NDArray[np.float64]
    wheel_momentum_Nms: NDArray[np.float64]
    wheel_torque_Nm: NDArray[np.float64]
    torque_requested_Nm: NDArray[np.float64]
    torque_achieved_Nm: NDArray[np.float64]
    torque_rw_Nm: NDArray[np.float64]
    torque_mtq_Nm: NDArray[np.float64]
    torque_rcs_Nm: NDArray[np.float64]
    mtq_dipole_Am2: NDArray[np.float64]
    propellant_kg: NDArray[np.float64]
    rcs_propellant_used_kg: float
    mode_history: list[str]
    ape_rad: NDArray[np.float64]
    ake_rad: NDArray[np.float64]
    rpe_rad: NDArray[np.float64]
    star_tracker_valid: NDArray[np.bool_]
    sun_sensor_valid: NDArray[np.bool_]
    mag_valid: NDArray[np.bool_]

    @property
    def ape_arcsec(self) -> NDArray[np.float64]:
        return self.ape_rad * ARCSEC_PER_RAD

    @property
    def ake_arcsec(self) -> NDArray[np.float64]:
        return self.ake_rad * ARCSEC_PER_RAD

    @property
    def rpe_arcsec(self) -> NDArray[np.float64]:
        return self.rpe_rad * ARCSEC_PER_RAD

    @property
    def ape_rms_arcsec(self) -> float:
        return float(np.sqrt(np.mean(self.ape_arcsec**2)))

    @property
    def ake_rms_arcsec(self) -> float:
        return float(np.sqrt(np.mean(self.ake_arcsec**2)))

    @property
    def rpe_rms_arcsec(self) -> float:
        return float(np.sqrt(np.mean(self.rpe_arcsec**2)))
