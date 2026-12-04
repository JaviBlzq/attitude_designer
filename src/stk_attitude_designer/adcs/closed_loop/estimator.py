"""Coarse attitude determination (TRIAD/QUEST) and 6-state Multiplicative EKF."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .types import (
    ARCSEC_PER_RAD,
    EstimatedState,
    ReferenceState,
    SensorMeasurement,
    dcm_to_quat,
    quat_conjugate,
    quat_from_rotvec,
    quat_multiply,
    quat_normalize,
    quat_to_dcm,
    rotvec_from_quat,
    skew,
)


def triad_attitude(
    v1_ref: NDArray[np.float64],
    v2_ref: NDArray[np.float64],
    v1_body: NDArray[np.float64],
    v2_body: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Compute scalar-last ``q_body_to_ref`` via the algebraic TRIAD algorithm.

    ``v1`` is treated as the higher-accuracy primary vector (e.g., Sun sensor)
    and ``v2`` as the secondary vector (e.g., magnetometer).
    """
    r1 = np.asarray(v1_ref, dtype=float).reshape(3)
    r2 = np.asarray(v2_ref, dtype=float).reshape(3)
    b1 = np.asarray(v1_body, dtype=float).reshape(3)
    b2 = np.asarray(v2_body, dtype=float).reshape(3)

    nr1, nb1 = float(np.linalg.norm(r1)), float(np.linalg.norm(b1))
    if nr1 < 1e-12 or nb1 < 1e-12:
        raise ValueError("Primary TRIAD vectors must be non-zero")
    t1_r = r1 / nr1
    t1_b = b1 / nb1

    cross_r = np.cross(t1_r, r2)
    cross_b = np.cross(t1_b, b2)
    ncr, ncb = float(np.linalg.norm(cross_r)), float(np.linalg.norm(cross_b))
    if ncr < 1e-10 or ncb < 1e-10:
        raise ValueError("TRIAD vectors are nearly collinear or zero")

    t2_r = cross_r / ncr
    t2_b = cross_b / ncb
    t3_r = np.cross(t1_r, t2_r)
    t3_b = np.cross(t1_b, t2_b)

    m_ref = np.column_stack((t1_r, t2_r, t3_r))
    m_body = np.column_stack((t1_b, t2_b, t3_b))
    r_body_to_ref = m_ref @ m_body.T
    return dcm_to_quat(r_body_to_ref)


def quest_attitude(
    ref_vectors: NDArray[np.float64],
    body_vectors: NDArray[np.float64],
    weights: NDArray[np.float64] | None = None,
) -> NDArray[np.float64]:
    """Solve Wahba's problem for scalar-last ``q_body_to_ref`` via Davenport's q-method.

    Maximizes ``sum_i w_i * (r_i^T R_body_to_ref b_i)`` for ``N >= 2`` vector pairs.
    """
    r_arr = np.asarray(ref_vectors, dtype=float)
    b_arr = np.asarray(body_vectors, dtype=float)
    if r_arr.ndim != 2 or b_arr.ndim != 2 or r_arr.shape != b_arr.shape or r_arr.shape[1] != 3:
        raise ValueError("ref_vectors and body_vectors must have matching shape (N, 3)")
    n = r_arr.shape[0]
    if n < 2:
        raise ValueError("At least two vector observations are required for QUEST")

    if weights is None:
        w = np.full(n, 1.0 / n, dtype=float)
    else:
        w = np.asarray(weights, dtype=float).reshape(n)
        if np.any(w <= 0.0) or not np.all(np.isfinite(w)):
            raise ValueError("QUEST weights must be positive and finite")
        w = w / float(np.sum(w))

    b_mat = np.zeros((3, 3), dtype=float)
    for i in range(n):
        rn = float(np.linalg.norm(r_arr[i]))
        bn = float(np.linalg.norm(b_arr[i]))
        if rn < 1e-12 or bn < 1e-12:
            raise ValueError("Observation vectors must be non-zero")
        ru = r_arr[i] / rn
        bu = b_arr[i] / bn
        b_mat += w[i] * np.outer(ru, bu)

    s_mat = b_mat + b_mat.T
    sigma = float(np.trace(b_mat))
    z_vec = np.array(
        [
            b_mat[2, 1] - b_mat[1, 2],
            b_mat[0, 2] - b_mat[2, 0],
            b_mat[1, 0] - b_mat[0, 1],
        ],
        dtype=float,
    )

    k_mat = np.zeros((4, 4), dtype=float)
    k_mat[:3, :3] = s_mat - sigma * np.eye(3)
    k_mat[:3, 3] = z_vec
    k_mat[3, :3] = z_vec
    k_mat[3, 3] = sigma

    eigvals, eigvecs = np.linalg.eigh(k_mat)
    best_q = eigvecs[:, int(np.argmax(eigvals))]
    return quat_normalize(best_q, canonical=True)


@dataclass
class MEKFConfig:
    """Noise and initialization parameters for the 6-state attitude/bias MEKF."""

    gyro_arw_rad_sqrt_s: float = math.radians(0.05) / 60.0
    gyro_rrw_rad_s_sqrt_s: float = math.radians(0.01) / (3600.0 * 60.0)
    star_tracker_sigma_rad: float = 10.0 / ARCSEC_PER_RAD
    sun_sensor_sigma_rad: float = math.radians(0.5)
    magnetometer_sigma_rad: float = math.radians(2.0)
    initial_attitude_sigma_rad: float = math.radians(5.0)
    initial_bias_sigma_rad_s: float = math.radians(2.0) / 3600.0
    use_vector_aiding_with_st: bool = False


class MEKF:
    """6-state Multiplicative Extended Kalman Filter (attitude error + gyro bias).

    Error state: ``dx = [delta_theta (3), delta_bias (3)]`` where
    ``q_true = q_est (x) [0.5 * delta_theta, 1]`` and ``delta_bias = b_true - b_est``.
    """

    def __init__(
        self,
        q_init: NDArray[np.float64] | None = None,
        bias_init_rad_s: NDArray[np.float64] | None = None,
        config: MEKFConfig | None = None,
        p_init: NDArray[np.float64] | None = None,
    ) -> None:
        self.config = config or MEKFConfig()
        self.q_est: NDArray[np.float64] = (
            quat_normalize(q_init, canonical=True)
            if q_init is not None
            else np.array([0.0, 0.0, 0.0, 1.0], dtype=float)
        )
        self.gyro_bias_rad_s: NDArray[np.float64] = (
            np.asarray(bias_init_rad_s, dtype=float).reshape(3).copy()
            if bias_init_rad_s is not None
            else np.zeros(3, dtype=float)
        )
        self.omega_est: NDArray[np.float64] = np.zeros(3, dtype=float)
        if p_init is not None:
            p_arr = np.asarray(p_init, dtype=float)
            if p_arr.shape != (6, 6):
                raise ValueError("p_init must be a 6x6 covariance matrix")
            self.P = 0.5 * (p_arr + p_arr.T)
        else:
            p_att = self.config.initial_attitude_sigma_rad**2
            p_bias = self.config.initial_bias_sigma_rad_s**2
            self.P = np.diag([p_att, p_att, p_att, p_bias, p_bias, p_bias]).astype(float)

    def state(self) -> EstimatedState:
        """Return a snapshot ``EstimatedState``."""
        return EstimatedState(
            q_est=self.q_est.copy(),
            omega_est=self.omega_est.copy(),
            gyro_bias_rad_s=self.gyro_bias_rad_s.copy(),
            cov_diag=np.maximum(0.0, np.diag(self.P)).copy(),
        )

    @staticmethod
    def state_transition_matrix(
        omega_est_rad_s: NDArray[np.float64], dt_s: float
    ) -> NDArray[np.float64]:
        """Exact closed-form 6x6 error-state transition matrix ``Phi = exp(F * dt)``.

        Continuous-time matrix:
        ``F = [[-skew(omega), -I_3], [0_3, 0_3]]``.
        """
        w = np.asarray(omega_est_rad_s, dtype=float).reshape(3)
        w_norm = float(np.linalg.norm(w))
        w_skew = skew(w)
        w_skew_sq = w_skew @ w_skew
        th = w_norm * dt_s
        eye3 = np.eye(3, dtype=float)

        if th < 1e-6:
            phi_11 = eye3 - dt_s * w_skew + 0.5 * (dt_s**2) * w_skew_sq
            phi_12 = -eye3 * dt_s + 0.5 * (dt_s**2) * w_skew - (dt_s**3 / 6.0) * w_skew_sq
        else:
            sin_th = math.sin(th)
            cos_th = math.cos(th)
            w2 = w_norm * w_norm
            w3 = w2 * w_norm
            phi_11 = eye3 - (sin_th / w_norm) * w_skew + ((1.0 - cos_th) / w2) * w_skew_sq
            phi_12 = (
                -eye3 * dt_s
                + ((1.0 - cos_th) / w2) * w_skew
                - ((th - sin_th) / w3) * w_skew_sq
            )

        phi = np.eye(6, dtype=float)
        phi[:3, :3] = phi_11
        phi[:3, 3:] = phi_12
        return phi

    def propagate(self, omega_meas_rad_s: NDArray[np.float64], dt_s: float) -> EstimatedState:
        """Propagate attitude estimate and 6x6 covariance forward by ``dt_s`` using gyro."""
        omega_meas = np.asarray(omega_meas_rad_s, dtype=float).reshape(3)
        self.omega_est = omega_meas - self.gyro_bias_rad_s
        if dt_s <= 0.0:
            return self.state()

        # Exact constant-rate quaternion propagation over dt_s
        dq_step = quat_from_rotvec(self.omega_est * dt_s)
        self.q_est = quat_normalize(quat_multiply(self.q_est, dq_step), canonical=True)

        phi = self.state_transition_matrix(self.omega_est, dt_s)

        sv2 = self.config.gyro_arw_rad_sqrt_s**2
        su2 = self.config.gyro_rrw_rad_s_sqrt_s**2
        eye3 = np.eye(3, dtype=float)
        q_d = np.zeros((6, 6), dtype=float)
        q_d[:3, :3] = (sv2 * dt_s + (su2 * (dt_s**3)) / 3.0) * eye3
        q_12 = -0.5 * su2 * (dt_s**2) * eye3
        q_d[:3, 3:] = q_12
        q_d[3:, :3] = q_12
        q_d[3:, 3:] = (su2 * dt_s) * eye3

        p_next = phi @ self.P @ phi.T + q_d
        self.P = 0.5 * (p_next + p_next.T)
        return self.state()

    def _apply_kalman_update(
        self,
        innovation: NDArray[np.float64],
        h_mat: NDArray[np.float64],
        r_mat: NDArray[np.float64],
    ) -> None:
        s_mat = h_mat @ self.P @ h_mat.T + r_mat
        k_gain = np.linalg.solve(s_mat, h_mat @ self.P).T
        dx = k_gain @ innovation

        # Multiplicative attitude reset + additive bias update
        delta_theta = dx[:3]
        delta_bias = dx[3:]
        self.q_est = quat_normalize(
            quat_multiply(self.q_est, quat_from_rotvec(delta_theta)), canonical=True
        )
        self.gyro_bias_rad_s = self.gyro_bias_rad_s + delta_bias

        # Joseph stabilized covariance update
        ikh = np.eye(6, dtype=float) - k_gain @ h_mat
        p_upd = ikh @ self.P @ ikh.T + k_gain @ r_mat @ k_gain.T
        self.P = 0.5 * (p_upd + p_upd.T)

    def update_star_tracker(
        self,
        q_meas: NDArray[np.float64],
        r_cov: NDArray[np.float64] | None = None,
    ) -> EstimatedState:
        """Fuse a star tracker quaternion measurement."""
        dq_meas = quat_multiply(quat_conjugate(self.q_est), quat_normalize(q_meas))
        innovation = rotvec_from_quat(dq_meas)
        h_mat = np.zeros((3, 6), dtype=float)
        h_mat[:3, :3] = np.eye(3, dtype=float)
        if r_cov is None:
            r_mat = (self.config.star_tracker_sigma_rad**2) * np.eye(3, dtype=float)
        else:
            r_mat = np.asarray(r_cov, dtype=float).reshape(3, 3)
        self._apply_kalman_update(innovation, h_mat, r_mat)
        return self.state()

    def update_vector(
        self,
        v_ref: NDArray[np.float64],
        v_body_meas: NDArray[np.float64],
        sigma_rad: float,
    ) -> EstimatedState:
        """Fuse a 3D unit-vector observation (Sun sensor or magnetometer)."""
        vr = np.asarray(v_ref, dtype=float).reshape(3)
        vb = np.asarray(v_body_meas, dtype=float).reshape(3)
        nr = float(np.linalg.norm(vr))
        nb = float(np.linalg.norm(vb))
        if nr < 1e-12 or nb < 1e-12:
            return self.state()

        vr_u = vr / nr
        vb_u = vb / nb
        v_pred = quat_to_dcm(self.q_est).T @ vr_u
        innovation = vb_u - v_pred

        h_mat = np.zeros((3, 6), dtype=float)
        h_mat[:3, :3] = skew(v_pred)
        r_mat = (max(sigma_rad, 1e-6) ** 2) * np.eye(3, dtype=float)
        self._apply_kalman_update(innovation, h_mat, r_mat)
        return self.state()

    def update(
        self,
        measurement: SensorMeasurement,
        ref: ReferenceState,
    ) -> EstimatedState:
        """Apply all available aiding sensor updates, or coast on gyro during outages."""
        st_used = False
        if measurement.star_tracker_valid and measurement.star_tracker_q is not None:
            self.update_star_tracker(measurement.star_tracker_q)
            st_used = True

        if (not st_used) or self.config.use_vector_aiding_with_st:
            if measurement.sun_valid and measurement.sun_body is not None and not ref.in_eclipse:
                self.update_vector(
                    ref.sun_dir_ref, measurement.sun_body, self.config.sun_sensor_sigma_rad
                )
            if (
                measurement.mag_valid
                and measurement.mag_body_T is not None
                and float(np.linalg.norm(ref.b_field_ref_T)) > 1e-12
            ):
                self.update_vector(
                    ref.b_field_ref_T, measurement.mag_body_T, self.config.magnetometer_sigma_rad
                )

        # Refresh rate estimate after any bias update
        self.omega_est = measurement.gyro_omega_rad_s - self.gyro_bias_rad_s
        return self.state()
