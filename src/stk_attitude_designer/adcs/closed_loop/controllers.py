"""Closed-loop spacecraft attitude and momentum management control laws."""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray
from scipy.linalg import solve_continuous_are

from .types import quat_error_body, quat_rotate_ref_to_body


def _clip_vector_norm(vec: NDArray[np.float64], max_norm: float | None) -> NDArray[np.float64]:
    if max_norm is None or max_norm <= 0.0:
        return vec
    norm = float(np.linalg.norm(vec))
    if norm > max_norm:
        return vec * (max_norm / norm)
    return vec


def bdot_detumble_law(
    omega_body_rad_s: NDArray[np.float64],
    b_body_T: NDArray[np.float64],
    gain_k: float = 1.0e7,
    *,
    b_dot_body_T_s: NDArray[np.float64] | None = None,
    max_dipole_Am2: float | NDArray[np.float64] | None = None,
) -> NDArray[np.float64]:
    """Compute magnetic detumbling dipole via the dissipative B-dot control law.

    By the transport theorem in the body frame, ``dB_body/dt ≈ -omega x B_body``.
    Therefore:

    ``m = -k * dB_body/dt = -k * (B_body x omega) = +k * (omega x B_body)``

    which yields the strictly dissipative magnetic torque:
    ``tau = m x B_body``, satisfying ``omega . tau = -k * ||omega x B_body||^2 <= 0``.
    If ``b_dot_body_T_s`` is supplied directly from magnetometer finite differences,
    ``m = -k * b_dot_body_T_s`` is used directly.
    """
    if gain_k < 0.0:
        raise ValueError("gain_k must be non-negative")
    if b_dot_body_T_s is not None:
        b_dot = np.asarray(b_dot_body_T_s, dtype=float).reshape(3)
        dipole = -gain_k * b_dot
    else:
        omega = np.asarray(omega_body_rad_s, dtype=float).reshape(3)
        b_vec = np.asarray(b_body_T, dtype=float).reshape(3)
        # dB_body/dt ≈ -omega x B = B x omega, so m = -k * dB/dt = k * (omega x B)
        dipole = gain_k * np.cross(omega, b_vec)

    if max_dipole_Am2 is not None:
        limit = np.broadcast_to(np.asarray(max_dipole_Am2, dtype=float), (3,))
        dipole = np.clip(dipole, -limit, limit)
    return dipole


def eigenaxis_slew_controller(
    q_est: NDArray[np.float64],
    omega_est_rad_s: NDArray[np.float64],
    q_target: NDArray[np.float64],
    omega_target_rad_s: NDArray[np.float64],
    inertia_kgm2: NDArray[np.float64],
    *,
    kp: float | NDArray[np.float64] | None = None,
    kd: float | NDArray[np.float64] | None = None,
    wn_rad_s: float = 0.25,
    damping_ratio: float = 0.85,
    alpha_target_rad_s2: NDArray[np.float64] | None = None,
    wheel_momentum_body_Nms: NDArray[np.float64] | None = None,
    max_slew_rate_rad_s: float | None = None,
    max_torque_Nm: float | NDArray[np.float64] | None = None,
    include_feedforward: bool = True,
) -> NDArray[np.float64]:
    """Quaternion-error eigenaxis PD controller with feedforward and rate/torque limits."""
    inertia = np.asarray(inertia_kgm2, dtype=float).reshape(3, 3)
    omega = np.asarray(omega_est_rad_s, dtype=float).reshape(3)
    omega_ref = np.asarray(omega_target_rad_s, dtype=float).reshape(3)
    alpha_ref = (
        np.asarray(alpha_target_rad_s2, dtype=float).reshape(3)
        if alpha_target_rad_s2 is not None
        else np.zeros(3, dtype=float)
    )
    hw_body = (
        np.asarray(wheel_momentum_body_Nms, dtype=float).reshape(3)
        if wheel_momentum_body_Nms is not None
        else np.zeros(3, dtype=float)
    )

    diag_i = np.maximum(np.diag(inertia), 1e-6)
    kp_vec = (
        np.broadcast_to(np.asarray(kp, dtype=float), (3,)).copy()
        if kp is not None
        else (wn_rad_s**2) * diag_i
    )
    kd_vec = (
        np.broadcast_to(np.asarray(kd, dtype=float), (3,)).copy()
        if kd is not None
        else (2.0 * damping_ratio * wn_rad_s) * diag_i
    )

    theta_err = quat_error_body(q_est, q_target)

    if max_slew_rate_rad_s is not None and max_slew_rate_rad_s > 0.0:
        # Cascaded rate-limited eigenaxis guidance; reduces identically to PD when unsaturated
        k_rate = kp_vec / np.maximum(kd_vec, 1e-9)
        desired_rate_err = _clip_vector_norm(-k_rate * theta_err, max_slew_rate_rad_s)
        omega_cmd = omega_ref + desired_rate_err
        tau_fb = -kd_vec * (omega - omega_cmd)
    else:
        tau_fb = -kp_vec * theta_err - kd_vec * (omega - omega_ref)

    tau_ff = np.zeros(3, dtype=float)
    if include_feedforward:
        tau_ff = inertia @ alpha_ref + np.cross(omega, inertia @ omega + hw_body)

    tau_cmd = tau_fb + tau_ff
    if max_torque_Nm is not None:
        limit = np.broadcast_to(np.asarray(max_torque_Nm, dtype=float), (3,))
        tau_cmd = np.clip(tau_cmd, -limit, limit)
    return tau_cmd


def compute_lqr_gain(
    inertia_kgm2: NDArray[np.float64],
    q_attitude_weight: float = 10.0,
    q_rate_weight: float = 20.0,
    r_torque_weight: float = 1.0,
) -> NDArray[np.float64]:
    """Compute the 3x6 LQR state-feedback gain ``K`` for linearized rigid-body dynamics.

    State vector: ``x = [theta_err (3), omega_err (3)]``, control: ``u = tau_fb (3)``.
    Dynamics: ``theta_dot = omega``, ``omega_dot = I^{-1} u``.
    """
    inertia = np.asarray(inertia_kgm2, dtype=float).reshape(3, 3)
    inv_i = np.linalg.inv(inertia)

    a_mat = np.zeros((6, 6), dtype=float)
    a_mat[:3, 3:] = np.eye(3, dtype=float)
    b_mat = np.zeros((6, 3), dtype=float)
    b_mat[3:, :] = inv_i

    q_mat = np.diag(
        [
            q_attitude_weight,
            q_attitude_weight,
            q_attitude_weight,
            q_rate_weight,
            q_rate_weight,
            q_rate_weight,
        ]
    ).astype(float)
    r_mat = r_torque_weight * np.eye(3, dtype=float)

    p_mat = solve_continuous_are(a_mat, b_mat, q_mat, r_mat)
    return np.linalg.solve(r_mat, b_mat.T @ p_mat)


def fine_pointing_pid_lqr(
    q_est: NDArray[np.float64],
    omega_est_rad_s: NDArray[np.float64],
    q_target: NDArray[np.float64],
    omega_target_rad_s: NDArray[np.float64],
    inertia_kgm2: NDArray[np.float64],
    *,
    mode: str = "lqr",
    integral_state: NDArray[np.float64] | None = None,
    dt_s: float = 0.1,
    wn_rad_s: float = 0.45,
    damping_ratio: float = 0.90,
    ki: float | NDArray[np.float64] | None = None,
    ki_scale: float = 0.02,
    integral_limit_rad_s: float = 0.05,
    lqr_gain: NDArray[np.float64] | None = None,
    alpha_target_rad_s2: NDArray[np.float64] | None = None,
    wheel_momentum_body_Nms: NDArray[np.float64] | None = None,
    max_torque_Nm: float | NDArray[np.float64] | None = None,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Fine-pointing attitude controller supporting LQR (with integral trim) or PID.

    Returns ``(tau_cmd_Nm, updated_integral_state)``.
    """
    inertia = np.asarray(inertia_kgm2, dtype=float).reshape(3, 3)
    omega = np.asarray(omega_est_rad_s, dtype=float).reshape(3)
    omega_ref = np.asarray(omega_target_rad_s, dtype=float).reshape(3)
    alpha_ref = (
        np.asarray(alpha_target_rad_s2, dtype=float).reshape(3)
        if alpha_target_rad_s2 is not None
        else np.zeros(3, dtype=float)
    )
    hw_body = (
        np.asarray(wheel_momentum_body_Nms, dtype=float).reshape(3)
        if wheel_momentum_body_Nms is not None
        else np.zeros(3, dtype=float)
    )

    theta_err = quat_error_body(q_est, q_target)
    omega_err = omega - omega_ref

    prev_int = (
        np.asarray(integral_state, dtype=float).reshape(3).copy()
        if integral_state is not None
        else np.zeros(3, dtype=float)
    )
    next_int = np.clip(
        prev_int + theta_err * max(0.0, dt_s),
        -integral_limit_rad_s,
        integral_limit_rad_s,
    )

    diag_i = np.maximum(np.diag(inertia), 1e-6)
    ki_vec = (
        np.broadcast_to(np.asarray(ki, dtype=float), (3,)).copy()
        if ki is not None
        else (ki_scale * (wn_rad_s**3)) * diag_i
    )

    if mode.lower() == "lqr":
        k_lqr = (
            np.asarray(lqr_gain, dtype=float).reshape(3, 6)
            if lqr_gain is not None
            else compute_lqr_gain(
                inertia,
                q_attitude_weight=max(1.0, (wn_rad_s**4) * float(np.mean(diag_i) ** 2)),
                q_rate_weight=max(1.0, (2.0 * damping_ratio * wn_rad_s) ** 2 * float(np.mean(diag_i) ** 2)),
                r_torque_weight=1.0,
            )
        )
        state_err = np.concatenate((theta_err, omega_err))
        tau_fb = -(k_lqr @ state_err) - ki_vec * next_int
    elif mode.lower() == "pid":
        kp_vec = (wn_rad_s**2) * diag_i
        kd_vec = (2.0 * damping_ratio * wn_rad_s) * diag_i
        tau_fb = -kp_vec * theta_err - kd_vec * omega_err - ki_vec * next_int
    else:
        raise ValueError(f"Unsupported fine pointing controller mode: {mode!r}")

    tau_ff = inertia @ alpha_ref + np.cross(omega, inertia @ omega + hw_body)
    tau_cmd = tau_fb + tau_ff
    if max_torque_Nm is not None:
        limit = np.broadcast_to(np.asarray(max_torque_Nm, dtype=float), (3,))
        tau_cmd = np.clip(tau_cmd, -limit, limit)
    return tau_cmd, next_int


def mtq_momentum_unloading_law(
    wheel_momentum_body_Nms: NDArray[np.float64],
    b_body_T: NDArray[np.float64],
    *,
    target_momentum_body_Nms: NDArray[np.float64] | None = None,
    gain_k: float = 0.05,
    max_dipole_Am2: float | NDArray[np.float64] | None = None,
) -> NDArray[np.float64]:
    """Cross-product magnetic momentum unloading law.

    Defines momentum error ``delta_h = h_target - h_current`` so that
    ``m = (k / ||B||^2) * (B x delta_h) = (k / ||B||^2) * ((h_current - h_target) x B)``.
    The resulting external magnetic torque on the spacecraft is:

    ``tau_mtq = m x B = -k * (h_excess - (h_excess . b_hat) * b_hat)``

    which removes the component of excess wheel momentum perpendicular to ``B``
    while keeping attitude steady under reaction-wheel control.
    """
    if gain_k < 0.0:
        raise ValueError("gain_k must be non-negative")
    h_curr = np.asarray(wheel_momentum_body_Nms, dtype=float).reshape(3)
    h_tgt = (
        np.asarray(target_momentum_body_Nms, dtype=float).reshape(3)
        if target_momentum_body_Nms is not None
        else np.zeros(3, dtype=float)
    )
    b_vec = np.asarray(b_body_T, dtype=float).reshape(3)
    b_sq = float(np.dot(b_vec, b_vec))
    if b_sq < 1e-20:
        return np.zeros(3, dtype=float)

    delta_h = h_tgt - h_curr
    dipole = (gain_k / b_sq) * np.cross(b_vec, delta_h)

    if max_dipole_Am2 is not None:
        limit = np.broadcast_to(np.asarray(max_dipole_Am2, dtype=float), (3,))
        dipole = np.clip(dipole, -limit, limit)
    return dipole


def sun_acquisition_controller(
    q_est: NDArray[np.float64],
    omega_est_rad_s: NDArray[np.float64],
    sun_dir_ref: NDArray[np.float64],
    inertia_kgm2: NDArray[np.float64],
    *,
    sun_pointing_body_axis: tuple[float, float, float] = (1.0, 0.0, 0.0),
    sun_body_meas: NDArray[np.float64] | None = None,
    wn_rad_s: float = 0.2,
    damping_ratio: float = 0.9,
    max_slew_rate_rad_s: float | None = None,
    max_torque_Nm: float | NDArray[np.float64] | None = None,
) -> tuple[NDArray[np.float64], float]:
    """Align ``sun_pointing_body_axis`` toward the Sun and damp all body rates.

    Returns ``(tau_cmd_Nm, sun_error_deg)``.
    """
    inertia = np.asarray(inertia_kgm2, dtype=float).reshape(3, 3)
    omega = np.asarray(omega_est_rad_s, dtype=float).reshape(3)
    desired_axis = np.asarray(sun_pointing_body_axis, dtype=float).reshape(3)
    desired_axis = desired_axis / float(np.linalg.norm(desired_axis))

    if sun_body_meas is not None:
        sun_body = np.asarray(sun_body_meas, dtype=float).reshape(3)
        sun_body = sun_body / max(float(np.linalg.norm(sun_body)), 1e-12)
    else:
        sun_body = quat_rotate_ref_to_body(q_est, sun_dir_ref)
        sun_body = sun_body / max(float(np.linalg.norm(sun_body)), 1e-12)

    cos_ang = float(np.clip(np.dot(desired_axis, sun_body), -1.0, 1.0))
    angle_rad = math.acos(cos_ang)
    cross_axis = np.cross(desired_axis, sun_body)
    cross_norm = float(np.linalg.norm(cross_axis))

    if cross_norm > 1e-9:
        # Rotating the body about +cross_axis moves desired_axis toward sun_body
        # (equivalently sun_body rotates toward desired_axis by -cross_axis).
        rot_axis = cross_axis / cross_norm
        sun_rot_err = -angle_rad * rot_axis
    elif cos_ang < 0.0:
        # 180-deg anti-aligned: pick any orthogonal slew axis
        ortho = np.array([0.0, 1.0, 0.0]) if abs(desired_axis[0]) > 0.9 else np.array([1.0, 0.0, 0.0])
        rot_axis = np.cross(desired_axis, ortho)
        rot_axis = rot_axis / float(np.linalg.norm(rot_axis))
        sun_rot_err = -math.pi * rot_axis
    else:
        sun_rot_err = np.zeros(3, dtype=float)

    diag_i = np.maximum(np.diag(inertia), 1e-6)
    kp_vec = (wn_rad_s**2) * diag_i
    kd_vec = (2.0 * damping_ratio * wn_rad_s) * diag_i
    if max_slew_rate_rad_s is not None and max_slew_rate_rad_s > 0.0:
        k_rate = kp_vec / np.maximum(kd_vec, 1e-9)
        desired_rate = _clip_vector_norm(-k_rate * sun_rot_err, max_slew_rate_rad_s)
        tau_cmd = -kd_vec * (omega - desired_rate)
    else:
        tau_cmd = -kp_vec * sun_rot_err - kd_vec * omega
    if max_torque_Nm is not None:
        limit = np.broadcast_to(np.asarray(max_torque_Nm, dtype=float), (3,))
        tau_cmd = np.clip(tau_cmd, -limit, limit)
    return tau_cmd, math.degrees(angle_rad)
