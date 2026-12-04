"""Closed-loop 6-DOF rigid-body + wheel RK4 plant simulator."""

from __future__ import annotations

import math
import typing

import numpy as np
from numpy.typing import NDArray

from .actuators import MagnetorquerBank, RCSThrusterBank, ReactionWheelBankPlant
from .controllers import (
    bdot_detumble_law,
    compute_lqr_gain,
    eigenaxis_slew_controller,
    fine_pointing_pid_lqr,
    mtq_momentum_unloading_law,
    sun_acquisition_controller,
)
from .estimator import MEKF, MEKFConfig
from .mode_machine import AOCSMode, AOCSModeMachine, ModeSignals
from .sensors import SensorSuite
from .types import (
    ClosedLoopConfig,
    ClosedLoopResult,
    EstimatedState,
    ReferenceState,
    SensorMeasurement,
    TruthState,
    quat_error_angle_rad,
    quat_error_body,
    quat_multiply,
    quat_normalize,
    quat_rotate_ref_to_body,
    quat_slerp,
)


def _make_reference_interpolator(
    time_grid_s: NDArray[np.float64],
    references: typing.Sequence[ReferenceState],
) -> typing.Callable[[float], ReferenceState]:
    if len(references) != len(time_grid_s):
        raise ValueError("Reference sequence length must match time_grid_s length")
    t_arr = np.asarray(time_grid_s, dtype=float)
    refs = list(references)

    def _lookup(t: float) -> ReferenceState:
        if t <= t_arr[0]:
            return refs[0]
        if t >= t_arr[-1]:
            return refs[-1]
        idx = int(np.searchsorted(t_arr, t, side="right")) - 1
        idx = max(0, min(idx, len(refs) - 2))
        t0, t1 = float(t_arr[idx]), float(t_arr[idx + 1])
        alpha = (t - t0) / max(t1 - t0, 1e-12)
        r0, r1 = refs[idx], refs[idx + 1]
        return ReferenceState(
            time_s=t,
            q_target_body_to_ref=quat_slerp(r0.q_target_body_to_ref, r1.q_target_body_to_ref, alpha),
            omega_target_body_rad_s=(1.0 - alpha) * r0.omega_target_body_rad_s
            + alpha * r1.omega_target_body_rad_s,
            alpha_target_body_rad_s2=(1.0 - alpha) * r0.alpha_target_body_rad_s2
            + alpha * r1.alpha_target_body_rad_s2,
            b_field_ref_T=(1.0 - alpha) * r0.b_field_ref_T + alpha * r1.b_field_ref_T,
            sun_dir_ref=(1.0 - alpha) * r0.sun_dir_ref + alpha * r1.sun_dir_ref,
            nadir_dir_ref=(1.0 - alpha) * r0.nadir_dir_ref + alpha * r1.nadir_dir_ref,
            in_eclipse=r0.in_eclipse if alpha < 0.5 else r1.in_eclipse,
            external_torque_body_Nm=(1.0 - alpha) * r0.external_torque_body_Nm
            + alpha * r1.external_torque_body_Nm,
            battery_soc=(1.0 - alpha) * r0.battery_soc + alpha * r1.battery_soc,
        )

    return _lookup


def coupled_dynamics_rhs(
    q_body_to_ref: NDArray[np.float64],
    omega_body_rad_s: NDArray[np.float64],
    h_w_Nms: NDArray[np.float64],
    inertia_kgm2: NDArray[np.float64],
    inertia_inv: NDArray[np.float64],
    wheel_bank: ReactionWheelBankPlant,
    mtq_bank: MagnetorquerBank,
    tau_rw_body_cmd_Nm: NDArray[np.float64],
    mtq_dipole_cmd_Am2: NDArray[np.float64],
    tau_rcs_body_Nm: NDArray[np.float64],
    b_field_ref_T: NDArray[np.float64],
    tau_ext_body_Nm: NDArray[np.float64],
    *,
    include_wheel_friction: bool = True,
) -> tuple[
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
]:
    """Evaluate coupled rigid-body + wheel Euler equations and quaternion kinematics.

    ``I * omega_dot + omega x (I * omega + A * h_w) = tau_rw + tau_mtq + tau_rcs + tau_ext``
    ``q_dot = 0.5 * (q (x) [omega, 0])``
    ``h_w_dot = tau_motor - tau_friction`` (clamped at wheel momentum saturation)
    with ``tau_rw = -A @ h_w_dot``.
    """
    qn = quat_normalize(q_body_to_ref)
    omega = np.asarray(omega_body_rad_s, dtype=float).reshape(3)
    omega_quat = np.array([omega[0], omega[1], omega[2], 0.0], dtype=float)
    q_dot = 0.5 * quat_multiply(qn, omega_quat)

    tau_rw, h_w_dot, _ = wheel_bank.compute_wheel_derivatives(
        tau_rw_body_cmd_Nm, h_w_Nms, include_friction=include_wheel_friction
    )
    b_body = quat_rotate_ref_to_body(qn, b_field_ref_T)
    tau_mtq, dipole_achieved = mtq_bank.command(mtq_dipole_cmd_Am2, b_body)

    h_total_body = inertia_kgm2 @ omega + wheel_bank.body_momentum(h_w_Nms)
    total_torque = tau_rw + tau_mtq + tau_rcs_body_Nm + tau_ext_body_Nm
    omega_dot = inertia_inv @ (total_torque - np.cross(omega, h_total_body))
    return q_dot, omega_dot, h_w_dot, tau_rw, tau_mtq, dipole_achieved


def rk4_step(
    truth: TruthState,
    dt_s: float,
    inertia_kgm2: NDArray[np.float64],
    inertia_inv: NDArray[np.float64],
    wheel_bank: ReactionWheelBankPlant,
    mtq_bank: MagnetorquerBank,
    rcs_bank: RCSThrusterBank,
    tau_rw_body_cmd_Nm: NDArray[np.float64],
    mtq_dipole_cmd_Am2: NDArray[np.float64],
    tau_rcs_body_cmd_Nm: NDArray[np.float64],
    b_field_ref_T: NDArray[np.float64],
    tau_ext_body_Nm: NDArray[np.float64],
    *,
    include_wheel_friction: bool = True,
) -> tuple[
    TruthState,
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
]:
    """Advance ``TruthState`` by ``dt_s`` via fixed-step 4th-order Runge-Kutta."""
    q0 = truth.q_body_to_ref
    w0 = truth.omega_body_rad_s
    h0 = truth.wheel_momentum_Nms

    # Discrete thruster pulse held constant over the integration sub-step
    tau_rcs, mdot_rcs = rcs_bank.command(tau_rcs_body_cmd_Nm, dt_s, truth.propellant_kg)

    k1_q, k1_w, k1_h, tau_rw0, tau_mtq0, m0 = coupled_dynamics_rhs(
        q0,
        w0,
        h0,
        inertia_kgm2,
        inertia_inv,
        wheel_bank,
        mtq_bank,
        tau_rw_body_cmd_Nm,
        mtq_dipole_cmd_Am2,
        tau_rcs,
        b_field_ref_T,
        tau_ext_body_Nm,
        include_wheel_friction=include_wheel_friction,
    )
    k2_q, k2_w, k2_h, _, _, _ = coupled_dynamics_rhs(
        q0 + 0.5 * dt_s * k1_q,
        w0 + 0.5 * dt_s * k1_w,
        h0 + 0.5 * dt_s * k1_h,
        inertia_kgm2,
        inertia_inv,
        wheel_bank,
        mtq_bank,
        tau_rw_body_cmd_Nm,
        mtq_dipole_cmd_Am2,
        tau_rcs,
        b_field_ref_T,
        tau_ext_body_Nm,
        include_wheel_friction=include_wheel_friction,
    )
    k3_q, k3_w, k3_h, _, _, _ = coupled_dynamics_rhs(
        q0 + 0.5 * dt_s * k2_q,
        w0 + 0.5 * dt_s * k2_w,
        h0 + 0.5 * dt_s * k2_h,
        inertia_kgm2,
        inertia_inv,
        wheel_bank,
        mtq_bank,
        tau_rw_body_cmd_Nm,
        mtq_dipole_cmd_Am2,
        tau_rcs,
        b_field_ref_T,
        tau_ext_body_Nm,
        include_wheel_friction=include_wheel_friction,
    )
    k4_q, k4_w, k4_h, _, _, _ = coupled_dynamics_rhs(
        q0 + dt_s * k3_q,
        w0 + dt_s * k3_w,
        h0 + dt_s * k3_h,
        inertia_kgm2,
        inertia_inv,
        wheel_bank,
        mtq_bank,
        tau_rw_body_cmd_Nm,
        mtq_dipole_cmd_Am2,
        tau_rcs,
        b_field_ref_T,
        tau_ext_body_Nm,
        include_wheel_friction=include_wheel_friction,
    )

    q_next = quat_normalize(q0 + (dt_s / 6.0) * (k1_q + 2.0 * k2_q + 2.0 * k3_q + k4_q))
    if float(np.dot(q_next, q0)) < 0.0:
        q_next = -q_next
    w_next = w0 + (dt_s / 6.0) * (k1_w + 2.0 * k2_w + 2.0 * k3_w + k4_w)
    h_next = h0 + (dt_s / 6.0) * (k1_h + 2.0 * k2_h + 2.0 * k3_h + k4_h)
    h_next = np.clip(h_next, -wheel_bank.max_momentum_Nms, wheel_bank.max_momentum_Nms)
    prop_next = max(0.0, truth.propellant_kg - mdot_rcs * dt_s)

    next_truth = TruthState(
        q_body_to_ref=q_next,
        omega_body_rad_s=w_next,
        wheel_momentum_Nms=h_next,
        propellant_kg=prop_next,
        mode=truth.mode,
    )
    return next_truth, tau_rw0, tau_mtq0, tau_rcs, m0, k1_h


def _compute_rpe_rad(
    time_s: NDArray[np.float64],
    q_true: NDArray[np.float64],
    q_target: NDArray[np.float64],
    window_s: float,
) -> NDArray[np.float64]:
    """Compute ECSS-E-ST-60-10C Relative Pointing Error over rolling window ``window_s``."""
    n = len(time_s)
    err_vecs = np.zeros((n, 3), dtype=float)
    for k in range(n):
        err_vecs[k] = quat_error_body(q_true[k], q_target[k])
    if window_s <= 0.0 or n <= 1:
        return np.zeros(n, dtype=float)

    rpe = np.zeros(n, dtype=float)
    left = 0
    running_sum = np.zeros(3, dtype=float)
    for right in range(n):
        running_sum += err_vecs[right]
        while left < right and (time_s[right] - time_s[left]) > window_s + 1e-12:
            running_sum -= err_vecs[left]
            left += 1
        count = right - left + 1
        mean_err = running_sum / count
        rpe[right] = float(np.linalg.norm(err_vecs[right] - mean_err))
    return rpe


def run_closed_loop_simulation(
    time_grid_s: NDArray[np.float64],
    reference_provider: typing.Sequence[ReferenceState] | typing.Callable[[float], ReferenceState],
    initial_truth: TruthState,
    config: ClosedLoopConfig,
    *,
    sensors: SensorSuite | None = None,
    estimator: MEKF | None = None,
    wheel_bank: ReactionWheelBankPlant | None = None,
    mtq_bank: MagnetorquerBank | None = None,
    rcs_bank: RCSThrusterBank | None = None,
    mode_machine: AOCSModeMachine | None = None,
    initial_estimate: EstimatedState | None = None,
    commanded_mode_fn: typing.Callable[[float], AOCSMode | None] | None = None,
    fault_fn: typing.Callable[[float], bool] | None = None,
    include_wheel_friction: bool = True,
) -> ClosedLoopResult:
    """Run fixed-step RK4 closed-loop 6-DOF AOCS simulation on a mission time grid."""
    t_grid = np.asarray(time_grid_s, dtype=float)
    if t_grid.ndim != 1 or len(t_grid) < 2 or np.any(np.diff(t_grid) <= 0.0):
        raise ValueError("time_grid_s must be a strictly increasing 1D array with at least 2 points")

    ref_fn = (
        reference_provider
        if callable(reference_provider)
        else _make_reference_interpolator(t_grid, reference_provider)
    )

    inertia = np.asarray(config.inertia_kgm2, dtype=float).reshape(3, 3)
    inertia_inv = np.linalg.inv(inertia)

    n_wheels = len(initial_truth.wheel_momentum_Nms)
    if wheel_bank is None:
        if n_wheels == 3:
            wheel_bank = ReactionWheelBankPlant()
        else:
            # Build default orthogonal/pyramid-like bank matching initial state length
            axes = np.zeros((3, n_wheels), dtype=float)
            for idx in range(n_wheels):
                axes[idx % 3, idx] = 1.0
            wheel_bank = ReactionWheelBankPlant(
                axes=axes,
                max_torque_Nm=np.full(n_wheels, 0.08, dtype=float),
                max_momentum_Nms=np.full(n_wheels, 4.0, dtype=float),
                wheel_inertia_kgm2=np.full(n_wheels, 0.001, dtype=float),
                viscous_friction_Nms_rad=np.full(n_wheels, 1.0e-6, dtype=float),
                coulomb_friction_Nm=np.full(n_wheels, 2.0e-4, dtype=float),
            )
    if wheel_bank.n_wheels != n_wheels:
        raise ValueError(
            f"initial_truth.wheel_momentum_Nms length ({n_wheels}) does not match "
            f"wheel_bank.n_wheels ({wheel_bank.n_wheels})"
        )

    mtq_bank = mtq_bank or MagnetorquerBank()
    rcs_bank = rcs_bank or RCSThrusterBank(enabled=config.enable_rcs)
    sensors = sensors or SensorSuite(seed=config.seed)

    if estimator is None:
        mekf_cfg = MEKFConfig(
            gyro_arw_rad_sqrt_s=max(sensors.gyro.sigma_v_rad_sqrt_s, 1e-7),
            gyro_rrw_rad_s_sqrt_s=max(sensors.gyro.sigma_u_rad_s_sqrt_s, 1e-10),
            star_tracker_sigma_rad=max(sensors.star_tracker.sigma_cross_rad, 1e-6),
            sun_sensor_sigma_rad=max(sensors.sun_sensor.sigma_rad, 1e-4),
        )
        q0_est = initial_estimate.q_est if initial_estimate is not None else initial_truth.q_body_to_ref
        b0_est = initial_estimate.gyro_bias_rad_s if initial_estimate is not None else np.zeros(3)
        estimator = MEKF(q_init=q0_est, bias_init_rad_s=b0_est, config=mekf_cfg)
        estimator.omega_est = (
            initial_estimate.omega_est.copy()
            if initial_estimate is not None
            else initial_truth.omega_body_rad_s.copy()
        )

    if mode_machine is None:
        init_mode_str = initial_truth.mode or config.initial_mode
        mode_machine = AOCSModeMachine(initial_mode=init_mode_str)

    # Precompute LQR gain once if fine pointing uses LQR
    lqr_gain: NDArray[np.float64] | None = None
    if config.fine_controller_type.lower() == "lqr":
        diag_i = np.maximum(np.diag(inertia), 1e-6)
        mean_i = float(np.mean(diag_i))
        lqr_gain = compute_lqr_gain(
            inertia,
            q_attitude_weight=max(1.0, (config.fine_wn_rad_s**4) * (mean_i**2)),
            q_rate_weight=max(
                1.0, (2.0 * config.fine_damping * config.fine_wn_rad_s) ** 2 * (mean_i**2)
            ),
            r_torque_weight=1.0,
        )

    n_samples = len(t_grid)
    q_true_hist = np.zeros((n_samples, 4), dtype=float)
    omega_true_hist = np.zeros((n_samples, 3), dtype=float)
    q_est_hist = np.zeros((n_samples, 4), dtype=float)
    omega_est_hist = np.zeros((n_samples, 3), dtype=float)
    bias_est_hist = np.zeros((n_samples, 3), dtype=float)
    cov_diag_hist = np.zeros((n_samples, 6), dtype=float)
    q_target_hist = np.zeros((n_samples, 4), dtype=float)
    wheel_mom_hist = np.zeros((n_samples, n_wheels), dtype=float)
    wheel_trq_hist = np.zeros((n_samples, n_wheels), dtype=float)
    trq_req_hist = np.zeros((n_samples, 3), dtype=float)
    trq_ach_hist = np.zeros((n_samples, 3), dtype=float)
    trq_rw_hist = np.zeros((n_samples, 3), dtype=float)
    trq_mtq_hist = np.zeros((n_samples, 3), dtype=float)
    trq_rcs_hist = np.zeros((n_samples, 3), dtype=float)
    mtq_dip_hist = np.zeros((n_samples, 3), dtype=float)
    prop_hist = np.zeros(n_samples, dtype=float)
    mode_hist: list[str] = [""] * n_samples
    st_valid_hist = np.zeros(n_samples, dtype=bool)
    sun_valid_hist = np.zeros(n_samples, dtype=bool)
    mag_valid_hist = np.zeros(n_samples, dtype=bool)

    truth = TruthState(
        q_body_to_ref=initial_truth.q_body_to_ref.copy(),
        omega_body_rad_s=initial_truth.omega_body_rad_s.copy(),
        wheel_momentum_Nms=initial_truth.wheel_momentum_Nms.copy(),
        propellant_kg=initial_truth.propellant_kg,
        mode=mode_machine.current_mode.value,
    )
    initial_propellant_kg = truth.propellant_kg
    integral_state = np.zeros(3, dtype=float)

    def _compute_control(
        mode: AOCSMode,
        est: EstimatedState,
        meas: SensorMeasurement,
        ref: ReferenceState,
        dt_ctrl: float,
    ) -> tuple[
        NDArray[np.float64],
        NDArray[np.float64],
        NDArray[np.float64],
        NDArray[np.float64],
    ]:
        """Return ``(tau_rw_cmd, mtq_dipole_cmd, tau_rcs_cmd, tau_requested_total)``."""
        nonlocal integral_state
        zeros3 = np.zeros(3, dtype=float)
        if not config.enable_control:
            return zeros3, zeros3, zeros3, zeros3

        hw_body = wheel_bank.body_momentum(truth.wheel_momentum_Nms)
        b_body_est = (
            meas.mag_body_T
            if (meas.mag_valid and meas.mag_body_T is not None)
            else quat_rotate_ref_to_body(est.q_est, ref.b_field_ref_T)
        )

        tau_rw_cmd = zeros3.copy()
        mtq_cmd = zeros3.copy()
        tau_rcs_cmd = zeros3.copy()

        if mode == AOCSMode.DETUMBLE:
            integral_state[:] = 0.0
            mtq_cmd = bdot_detumble_law(
                est.omega_est,
                b_body_est,
                gain_k=config.bdot_gain_k,
                max_dipole_Am2=mtq_bank.max_dipole_Am2,
            )
            tau_req = np.cross(mtq_cmd, b_body_est)
            return tau_rw_cmd, mtq_cmd, tau_rcs_cmd, tau_req

        if mode == AOCSMode.SAFE_FAULT:
            integral_state[:] = 0.0
            rate_deg_s = math.degrees(float(np.linalg.norm(est.omega_est)))
            if rate_deg_s > mode_machine.thresholds.detumble_exit_rate_deg_s:
                mtq_cmd = bdot_detumble_law(
                    est.omega_est,
                    b_body_est,
                    gain_k=config.bdot_gain_k,
                    max_dipole_Am2=mtq_bank.max_dipole_Am2,
                )
            tau_req = np.cross(mtq_cmd, b_body_est)
            return tau_rw_cmd, mtq_cmd, tau_rcs_cmd, tau_req

        if mode == AOCSMode.SAFE_SUN_ACQ:
            integral_state[:] = 0.0
            sun_meas = meas.sun_body if (meas.sun_valid and meas.sun_body is not None) else None
            tau_rw_cmd, _ = sun_acquisition_controller(
                est.q_est,
                est.omega_est,
                ref.sun_dir_ref,
                inertia,
                sun_pointing_body_axis=config.sun_pointing_body_axis,
                sun_body_meas=sun_meas,
                wn_rad_s=config.slew_wn_rad_s,
                damping_ratio=config.slew_damping,
                max_slew_rate_rad_s=config.slew_max_rate_rad_s,
            )
            if config.enable_mtq_unloading and mtq_bank.enabled:
                mtq_cmd = mtq_momentum_unloading_law(
                    hw_body,
                    b_body_est,
                    gain_k=config.unload_gain_k,
                    max_dipole_Am2=mtq_bank.max_dipole_Am2,
                )
            return tau_rw_cmd, mtq_cmd, tau_rcs_cmd, tau_rw_cmd

        if mode == AOCSMode.COARSE_NADIR:
            integral_state[:] = 0.0
            tau_rw_cmd = eigenaxis_slew_controller(
                est.q_est,
                est.omega_est,
                ref.q_target_body_to_ref,
                ref.omega_target_body_rad_s,
                inertia,
                wn_rad_s=config.slew_wn_rad_s,
                damping_ratio=config.slew_damping,
                alpha_target_rad_s2=ref.alpha_target_body_rad_s2,
                wheel_momentum_body_Nms=hw_body,
                max_slew_rate_rad_s=config.slew_max_rate_rad_s,
            )
            if config.enable_mtq_unloading and mtq_bank.enabled:
                mtq_cmd = mtq_momentum_unloading_law(
                    hw_body,
                    b_body_est,
                    gain_k=config.unload_gain_k,
                    max_dipole_Am2=mtq_bank.max_dipole_Am2,
                )
            return tau_rw_cmd, mtq_cmd, tau_rcs_cmd, tau_rw_cmd

        if mode == AOCSMode.TARGET_TRACK:
            err_deg = math.degrees(quat_error_angle_rad(est.q_est, ref.q_target_body_to_ref))
            if err_deg > 2.0:
                integral_state[:] = 0.0
                tau_rw_cmd = eigenaxis_slew_controller(
                    est.q_est,
                    est.omega_est,
                    ref.q_target_body_to_ref,
                    ref.omega_target_body_rad_s,
                    inertia,
                    wn_rad_s=config.slew_wn_rad_s,
                    damping_ratio=config.slew_damping,
                    alpha_target_rad_s2=ref.alpha_target_body_rad_s2,
                    wheel_momentum_body_Nms=hw_body,
                    max_slew_rate_rad_s=config.slew_max_rate_rad_s,
                )
            else:
                tau_rw_cmd, integral_state = fine_pointing_pid_lqr(
                    est.q_est,
                    est.omega_est,
                    ref.q_target_body_to_ref,
                    ref.omega_target_body_rad_s,
                    inertia,
                    mode=config.fine_controller_type,
                    integral_state=integral_state,
                    dt_s=dt_ctrl,
                    wn_rad_s=config.fine_wn_rad_s,
                    damping_ratio=config.fine_damping,
                    ki_scale=config.fine_ki_scale,
                    lqr_gain=lqr_gain,
                    alpha_target_rad_s2=ref.alpha_target_body_rad_s2,
                    wheel_momentum_body_Nms=hw_body,
                )
            if config.enable_mtq_unloading and mtq_bank.enabled:
                mtq_cmd = mtq_momentum_unloading_law(
                    hw_body,
                    b_body_est,
                    gain_k=config.unload_gain_k,
                    max_dipole_Am2=mtq_bank.max_dipole_Am2,
                )
            return tau_rw_cmd, mtq_cmd, tau_rcs_cmd, tau_rw_cmd

        if mode == AOCSMode.MOMENTUM_UNLOAD:
            tau_rw_cmd, integral_state = fine_pointing_pid_lqr(
                est.q_est,
                est.omega_est,
                ref.q_target_body_to_ref,
                ref.omega_target_body_rad_s,
                inertia,
                mode=config.fine_controller_type,
                integral_state=integral_state,
                dt_s=dt_ctrl,
                wn_rad_s=config.fine_wn_rad_s,
                damping_ratio=config.fine_damping,
                ki_scale=config.fine_ki_scale,
                lqr_gain=lqr_gain,
                alpha_target_rad_s2=ref.alpha_target_body_rad_s2,
                wheel_momentum_body_Nms=hw_body,
            )
            if mtq_bank.enabled:
                mtq_cmd = mtq_momentum_unloading_law(
                    hw_body,
                    b_body_est,
                    gain_k=2.0 * config.unload_gain_k,
                    max_dipole_Am2=mtq_bank.max_dipole_Am2,
                )
            if config.enable_rcs and rcs_bank.enabled:
                # External torque opposing excess wheel momentum
                tau_rcs_cmd = -config.unload_gain_k * hw_body
            return tau_rw_cmd, mtq_cmd, tau_rcs_cmd, tau_rw_cmd

        # Default: FINE_NADIR
        tau_rw_cmd, integral_state = fine_pointing_pid_lqr(
            est.q_est,
            est.omega_est,
            ref.q_target_body_to_ref,
            ref.omega_target_body_rad_s,
            inertia,
            mode=config.fine_controller_type,
            integral_state=integral_state,
            dt_s=dt_ctrl,
            wn_rad_s=config.fine_wn_rad_s,
            damping_ratio=config.fine_damping,
            ki_scale=config.fine_ki_scale,
            lqr_gain=lqr_gain,
            alpha_target_rad_s2=ref.alpha_target_body_rad_s2,
            wheel_momentum_body_Nms=hw_body,
        )
        if config.enable_mtq_unloading and mtq_bank.enabled:
            mtq_cmd = mtq_momentum_unloading_law(
                hw_body,
                b_body_est,
                gain_k=config.unload_gain_k,
                max_dipole_Am2=mtq_bank.max_dipole_Am2,
            )
        return tau_rw_cmd, mtq_cmd, tau_rcs_cmd, tau_rw_cmd

    def _sense_and_estimate(
        t_now: float,
        dt_step: float,
        ref_now: ReferenceState,
    ) -> tuple[EstimatedState, SensorMeasurement]:
        meas = sensors.sample(t_now, dt_step, truth, ref_now)
        if config.use_estimator:
            estimator.propagate(meas.gyro_omega_rad_s, dt_step)
            est = estimator.update(meas, ref_now)
        else:
            est = EstimatedState(
                q_est=truth.q_body_to_ref.copy(),
                omega_est=truth.omega_body_rad_s.copy(),
                gyro_bias_rad_s=np.zeros(3, dtype=float),
                cov_diag=np.zeros(6, dtype=float),
            )
        return est, meas

    def _evaluate_mode(
        t_now: float,
        est_now: EstimatedState,
        meas_now: SensorMeasurement,
        ref_now: ReferenceState,
    ) -> AOCSMode:
        if not config.use_mode_machine:
            return mode_machine.current_mode

        sun_axis = np.asarray(config.sun_pointing_body_axis, dtype=float)
        sun_axis = sun_axis / float(np.linalg.norm(sun_axis))
        sun_body = (
            meas_now.sun_body
            if (meas_now.sun_valid and meas_now.sun_body is not None)
            else quat_rotate_ref_to_body(est_now.q_est, ref_now.sun_dir_ref)
        )
        sun_norm = float(np.linalg.norm(sun_body))
        sun_cos = float(np.clip(np.dot(sun_axis, sun_body / max(sun_norm, 1e-12)), -1.0, 1.0))
        sun_err_deg = math.degrees(math.acos(sun_cos))

        signals = ModeSignals(
            time_s=t_now,
            body_rate_deg_s=math.degrees(float(np.linalg.norm(est_now.omega_est))),
            pointing_error_deg=math.degrees(
                quat_error_angle_rad(est_now.q_est, ref_now.q_target_body_to_ref)
            ),
            sun_error_deg=sun_err_deg,
            battery_soc=ref_now.battery_soc,
            rw_saturation_fraction=wheel_bank.max_saturation_fraction(truth.wheel_momentum_Nms),
            star_tracker_valid=(meas_now.star_tracker_valid or not meas_now.star_tracker_blinded)
            if sensors.star_tracker.enabled
            else False,
            sun_visible=not ref_now.in_eclipse,
            fault_active=bool(fault_fn(t_now)) if fault_fn is not None else False,
            commanded_mode=commanded_mode_fn(t_now) if commanded_mode_fn is not None else None,
        )
        active = mode_machine.update(signals)
        truth.mode = active.value
        return active

    # Initial sample at t_grid[0]
    ref0 = ref_fn(float(t_grid[0]))
    est_curr, meas_curr = _sense_and_estimate(float(t_grid[0]), 0.0, ref0)
    active_mode = _evaluate_mode(float(t_grid[0]), est_curr, meas_curr, ref0)
    last_tau_req = np.zeros(3, dtype=float)
    last_tau_rw = np.zeros(3, dtype=float)
    last_tau_mtq = np.zeros(3, dtype=float)
    last_tau_rcs = np.zeros(3, dtype=float)
    last_mtq_dip = np.zeros(3, dtype=float)
    last_hw_dot = np.zeros(n_wheels, dtype=float)

    def _record(idx: int, ref_rec: ReferenceState) -> None:
        q_true_hist[idx] = truth.q_body_to_ref
        omega_true_hist[idx] = truth.omega_body_rad_s
        q_est_hist[idx] = est_curr.q_est
        omega_est_hist[idx] = est_curr.omega_est
        bias_est_hist[idx] = est_curr.gyro_bias_rad_s
        cov_diag_hist[idx] = est_curr.cov_diag
        q_target_hist[idx] = ref_rec.q_target_body_to_ref
        wheel_mom_hist[idx] = truth.wheel_momentum_Nms
        wheel_trq_hist[idx] = last_hw_dot
        trq_req_hist[idx] = last_tau_req
        trq_ach_hist[idx] = last_tau_rw + last_tau_mtq + last_tau_rcs
        trq_rw_hist[idx] = last_tau_rw
        trq_mtq_hist[idx] = last_tau_mtq
        trq_rcs_hist[idx] = last_tau_rcs
        mtq_dip_hist[idx] = last_mtq_dip
        prop_hist[idx] = truth.propellant_kg
        mode_hist[idx] = active_mode.value
        st_valid_hist[idx] = meas_curr.star_tracker_valid
        sun_valid_hist[idx] = meas_curr.sun_valid
        mag_valid_hist[idx] = meas_curr.mag_valid

    _record(0, ref0)

    # Fixed-step RK4 integration across each output interval
    for k in range(n_samples - 1):
        t_start = float(t_grid[k])
        t_end = float(t_grid[k + 1])
        span = t_end - t_start
        n_sub = max(1, math.ceil(span / config.dt_sim_s - 1e-12))
        dt = span / n_sub

        for s in range(n_sub):
            t_now = t_start + s * dt
            ref_now = ref_fn(t_now)

            tau_rw_cmd, mtq_cmd, tau_rcs_cmd, tau_req = _compute_control(
                active_mode, est_curr, meas_curr, ref_now, dt
            )
            truth, tau_rw, tau_mtq, tau_rcs, m_ach, hw_dot = rk4_step(
                truth,
                dt,
                inertia,
                inertia_inv,
                wheel_bank,
                mtq_bank,
                rcs_bank,
                tau_rw_cmd,
                mtq_cmd,
                tau_rcs_cmd,
                ref_now.b_field_ref_T,
                ref_now.external_torque_body_Nm,
                include_wheel_friction=include_wheel_friction,
            )

            t_next = t_start + (s + 1) * dt
            ref_next = ref_fn(t_next)
            est_curr, meas_curr = _sense_and_estimate(t_next, dt, ref_next)
            active_mode = _evaluate_mode(t_next, est_curr, meas_curr, ref_next)

            last_tau_req = tau_req
            last_tau_rw = tau_rw
            last_tau_mtq = tau_mtq
            last_tau_rcs = tau_rcs
            last_mtq_dip = m_ach
            last_hw_dot = hw_dot

        ref_end = ref_fn(t_end)
        # Re-evaluate instantaneous MTQ cross-product torque at the recorded state t_end
        b_body_end = quat_rotate_ref_to_body(truth.q_body_to_ref, ref_end.b_field_ref_T)
        last_tau_mtq, last_mtq_dip = mtq_bank.command(last_mtq_dip, b_body_end)
        _record(k + 1, ref_end)

    ape_rad = np.array(
        [quat_error_angle_rad(q_true_hist[i], q_target_hist[i]) for i in range(n_samples)],
        dtype=float,
    )
    ake_rad = np.array(
        [quat_error_angle_rad(q_true_hist[i], q_est_hist[i]) for i in range(n_samples)],
        dtype=float,
    )
    rpe_rad = _compute_rpe_rad(t_grid, q_true_hist, q_target_hist, config.rpe_window_s)

    return ClosedLoopResult(
        time_s=t_grid.copy(),
        q_true=q_true_hist,
        omega_true_rad_s=omega_true_hist,
        q_est=q_est_hist,
        omega_est_rad_s=omega_est_hist,
        gyro_bias_est_rad_s=bias_est_hist,
        cov_diag=cov_diag_hist,
        q_target=q_target_hist,
        wheel_momentum_Nms=wheel_mom_hist,
        wheel_torque_Nm=wheel_trq_hist,
        torque_requested_Nm=trq_req_hist,
        torque_achieved_Nm=trq_ach_hist,
        torque_rw_Nm=trq_rw_hist,
        torque_mtq_Nm=trq_mtq_hist,
        torque_rcs_Nm=trq_rcs_hist,
        mtq_dipole_Am2=mtq_dip_hist,
        propellant_kg=prop_hist,
        rcs_propellant_used_kg=max(0.0, initial_propellant_kg - float(prop_hist[-1])),
        mode_history=mode_hist,
        ape_rad=ape_rad,
        ake_rad=ake_rad,
        rpe_rad=rpe_rad,
        star_tracker_valid=st_valid_hist,
        sun_sensor_valid=sun_valid_hist,
        mag_valid=mag_valid_hist,
    )
