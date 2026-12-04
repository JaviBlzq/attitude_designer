"""Tests for the Tier P1 closed-loop 6-DOF AOCS simulation core."""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.linalg import expm

from stk_attitude_designer.adcs.closed_loop import (
    MEKF,
    AOCSMode,
    AOCSModeMachine,
    ClosedLoopConfig,
    GyroIMUModel,
    MagnetometerModel,
    MagnetorquerBank,
    MEKFConfig,
    ModeSignals,
    ModeThresholds,
    RCSThrusterBank,
    ReactionWheelBankPlant,
    ReferenceState,
    SensorSuite,
    StarTrackerModel,
    SunSensorModel,
    TruthState,
    bdot_detumble_law,
    eigenaxis_slew_controller,
    fine_pointing_pid_lqr,
    mtq_momentum_unloading_law,
    quat_error_angle_rad,
    quat_from_rotvec,
    quat_multiply,
    quat_rotate_body_to_ref,
    quat_rotate_ref_to_body,
    quat_to_dcm,
    quest_attitude,
    run_closed_loop_simulation,
    skew,
    triad_attitude,
)
from stk_attitude_designer.adcs.wheel import ReactionWheel


def _pyramid_wheel_bank(
    max_torque: float = 0.08,
    max_momentum: float = 4.0,
    viscous: float = 0.0,
    coulomb: float = 0.0,
) -> ReactionWheelBankPlant:
    """4-wheel NASA-style pyramid bank for testing coupled multi-wheel dynamics."""
    beta = math.radians(54.7356)
    cb, sb = math.cos(beta), math.sin(beta)
    axes = np.array(
        [
            [sb, -sb, 0.0, 0.0],
            [0.0, 0.0, sb, -sb],
            [cb, cb, cb, cb],
        ],
        dtype=float,
    )
    return ReactionWheelBankPlant(
        axes=axes,
        max_torque_Nm=np.full(4, max_torque),
        max_momentum_Nms=np.full(4, max_momentum),
        wheel_inertia_kgm2=np.full(4, 0.001),
        viscous_friction_Nms_rad=np.full(4, viscous),
        coulomb_friction_Nm=np.full(4, coulomb),
    )


# ---------------------------------------------------------------------------
# (a) Torque-free angular momentum conservation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("include_friction", [False, True])
def test_torque_free_angular_momentum_conservation(include_friction: bool) -> None:
    """Coupled rigid-body + wheel RK4 conserves inertial angular momentum vector."""
    inertia = np.array(
        [
            [12.0, 0.8, -0.4],
            [0.8, 15.0, 0.5],
            [-0.4, 0.5, 10.0],
        ],
        dtype=float,
    )
    wheel_bank = _pyramid_wheel_bank(
        viscous=2.0e-5 if include_friction else 0.0,
        coulomb=5.0e-4 if include_friction else 0.0,
    )
    q0 = quat_from_rotvec(np.array([0.4, -0.25, 0.3]))
    omega0 = np.array([0.12, -0.09, 0.07], dtype=float)
    hw0 = np.array([0.4, -0.3, 0.25, -0.15], dtype=float)

    truth0 = TruthState(
        q_body_to_ref=q0,
        omega_body_rad_s=omega0,
        wheel_momentum_Nms=hw0,
        mode=AOCSMode.FINE_NADIR.value,
    )
    config = ClosedLoopConfig(
        inertia_kgm2=inertia,
        dt_sim_s=0.05,
        enable_control=False,
        use_estimator=False,
        use_mode_machine=False,
    )
    time_grid = np.linspace(0.0, 80.0, 161)
    result = run_closed_loop_simulation(
        time_grid,
        lambda t: ReferenceState(time_s=t),
        truth0,
        config,
        wheel_bank=wheel_bank,
        include_wheel_friction=include_friction,
    )

    # Check quaternion normalization across entire trajectory
    q_norms = np.linalg.norm(result.q_true, axis=1)
    assert np.allclose(q_norms, 1.0, atol=1e-12)

    # Inertial total angular momentum H_ref = R_body_to_ref @ (I * omega + A * h_w)
    h_ref = np.zeros((len(time_grid), 3), dtype=float)
    for k in range(len(time_grid)):
        h_body = inertia @ result.omega_true_rad_s[k] + wheel_bank.body_momentum(
            result.wheel_momentum_Nms[k]
        )
        h_ref[k] = quat_rotate_body_to_ref(result.q_true[k], h_body)

    drift = np.linalg.norm(h_ref - h_ref[0], axis=1)
    assert float(np.max(drift)) < 1e-7

    # In frictionless torque-free motion, body kinetic energy and wheel momenta are invariant
    if not include_friction:
        ke = 0.5 * np.einsum("ij,jk,ik->i", result.omega_true_rad_s, inertia, result.omega_true_rad_s)
        assert float(np.max(np.abs(ke - ke[0]))) < 1e-7
        assert np.allclose(result.wheel_momentum_Nms, hw0[None, :], atol=1e-12)
    else:
        # Internal friction slows wheels while exact equal-and-opposite torque preserves H_ref
        assert float(np.linalg.norm(result.wheel_momentum_Nms[-1])) < float(np.linalg.norm(hw0))


# ---------------------------------------------------------------------------
# (b) B-dot detumbling
# ---------------------------------------------------------------------------


def test_bdot_detumbling_reduces_high_tumble_below_half_deg_per_sec() -> None:
    """B-dot magnetic detumbling damps high 3-axis tumble rate below 0.5 deg/s."""
    inertia = np.diag([0.8, 1.0, 0.7])
    omega0 = np.deg2rad(np.array([8.0, -6.0, 5.0], dtype=float))
    assert math.degrees(float(np.linalg.norm(omega0))) > 10.0

    truth0 = TruthState(
        q_body_to_ref=np.array([0.0, 0.0, 0.0, 1.0]),
        omega_body_rad_s=omega0,
        wheel_momentum_Nms=np.zeros(3),
        mode=AOCSMode.DETUMBLE.value,
    )
    mtq_bank = MagnetorquerBank(max_dipole_Am2=(15.0, 15.0, 15.0))
    config = ClosedLoopConfig(
        inertia_kgm2=inertia,
        dt_sim_s=0.25,
        initial_mode=AOCSMode.DETUMBLE.value,
        use_mode_machine=False,
        use_estimator=False,
        enable_control=True,
        bdot_gain_k=1.5e7,
    )

    # Inclined LEO-like rotating geomagnetic field so B sweeps all 3 inertial axes
    w_mag = 2.0 * math.pi / 400.0

    def ref_fn(t: float) -> ReferenceState:
        b_ref = np.array(
            [
                3.0e-5 * math.cos(w_mag * t),
                2.5e-5 * math.sin(w_mag * t),
                3.5e-5 * math.cos(0.5 * w_mag * t + 0.4),
            ],
            dtype=float,
        )
        return ReferenceState(time_s=t, b_field_ref_T=b_ref)

    time_grid = np.linspace(0.0, 600.0, 601)
    result = run_closed_loop_simulation(
        time_grid,
        ref_fn,
        truth0,
        config,
        mtq_bank=mtq_bank,
        include_wheel_friction=False,
    )

    rates_deg_s = np.rad2deg(np.linalg.norm(result.omega_true_rad_s, axis=1))
    assert rates_deg_s[0] > 10.0
    assert rates_deg_s[-1] < 0.5

    # Physical cross-product check: tau_mtq must always be orthogonal to B_body
    for k in range(1, len(time_grid), 10):
        b_body = quat_rotate_ref_to_body(result.q_true[k], ref_fn(float(time_grid[k])).b_field_ref_T)
        dot_tb = float(np.dot(result.torque_mtq_Nm[k], b_body))
        assert abs(dot_tb) < 1e-12


def test_bdot_law_is_strictly_dissipative() -> None:
    """Both kinematic and b_dot forms of bdot_detumble_law yield omega . (m x B) <= 0."""
    omega = np.array([0.15, -0.2, 0.08])
    b_body = np.array([2.0e-5, 1.5e-5, -3.0e-5])
    m_kin = bdot_detumble_law(omega, b_body, gain_k=1.0e5)
    tau_kin = np.cross(m_kin, b_body)
    assert float(np.dot(omega, tau_kin)) < 0.0

    b_dot = -np.cross(omega, b_body)
    m_dot = bdot_detumble_law(omega, b_body, gain_k=1.0e5, b_dot_body_T_s=b_dot)
    assert np.allclose(m_kin, m_dot, atol=1e-12)


# ---------------------------------------------------------------------------
# (c) TRIAD/QUEST + MEKF convergence and outage coasting
# ---------------------------------------------------------------------------


def test_triad_and_quest_recover_exact_attitude() -> None:
    """TRIAD and QUEST recover true scalar-last q_body_to_ref on clean vector pairs."""
    q_true = quat_from_rotvec(np.array([0.7, -0.5, 0.9]))
    r_mat = quat_to_dcm(q_true)

    v1_ref = np.array([1.0, 0.2, -0.3])
    v2_ref = np.array([-0.4, 0.9, 0.5])
    v3_ref = np.array([0.2, -0.6, 0.8])

    v1_body = r_mat.T @ v1_ref
    v2_body = r_mat.T @ v2_ref
    v3_body = r_mat.T @ v3_ref

    q_triad = triad_attitude(v1_ref, v2_ref, v1_body, v2_body)
    assert quat_error_angle_rad(q_triad, q_true) < 1e-10

    q_quest = quest_attitude(
        np.vstack((v1_ref, v2_ref, v3_ref)),
        np.vstack((v1_body, v2_body, v3_body)),
        weights=np.array([0.6, 0.25, 0.15]),
    )
    assert quat_error_angle_rad(q_quest, q_true) < 1e-10


def test_mekf_state_transition_matches_matrix_exponential() -> None:
    """Closed-form MEKF Phi matches scipy.linalg.expm(F * dt) to machine precision."""
    omega = np.array([0.08, -0.05, 0.12])
    dt = 0.2
    f_mat = np.zeros((6, 6), dtype=float)
    f_mat[:3, :3] = -skew(omega)
    f_mat[:3, 3:] = -np.eye(3)

    phi_exact = expm(f_mat * dt)
    phi_closed = MEKF.state_transition_matrix(omega, dt)
    assert np.allclose(phi_closed, phi_exact, atol=1e-12)


def test_mekf_converges_and_coasts_cleanly_through_blinding_and_eclipse() -> None:
    """MEKF converges on attitude + gyro bias, coasts during full optical outage, and recovers."""
    true_bias_deg_hr = (15.0, -12.0, 10.0)
    true_bias_rad_s = np.deg2rad(np.array(true_bias_deg_hr)) / 3600.0

    sensors = SensorSuite(
        star_tracker=StarTrackerModel(
            nea_cross_boresight_arcsec=5.0,
            nea_roll_arcsec=25.0,
            boresight_body=(0.0, 0.0, 1.0),
            update_rate_hz=5.0,
            sun_exclusion_deg=35.0,
            earth_exclusion_deg=20.0,
        ),
        gyro=GyroIMUModel(
            arw_deg_sqrt_hr=0.02,
            rrw_deg_hr_sqrt_hr=0.005,
            bias_instability_deg_hr=0.02,
            initial_bias_deg_hr=true_bias_deg_hr,
        ),
        sun_sensor=SunSensorModel(fov_half_angle_deg=60.0, noise_deg=0.2),
        magnetometer=MagnetometerModel(enabled=False),  # Force pure gyro coasting in outage
        seed=123,
    )

    mekf = MEKF(
        q_init=quat_from_rotvec(np.deg2rad([10.0, -8.0, 6.0])),
        bias_init_rad_s=np.zeros(3),
        config=MEKFConfig(
            gyro_arw_rad_sqrt_s=sensors.gyro.sigma_v_rad_sqrt_s,
            gyro_rrw_rad_s_sqrt_s=sensors.gyro.sigma_u_rad_s_sqrt_s,
            star_tracker_sigma_rad=sensors.star_tracker.sigma_cross_rad,
            initial_attitude_sigma_rad=math.radians(15.0),
            initial_bias_sigma_rad_s=math.radians(30.0) / 3600.0,
        ),
    )

    dt = 0.2
    q_true = np.array([0.0, 0.0, 0.0, 1.0], dtype=float)
    omega_true = np.array([0.004, -0.003, 0.002], dtype=float)

    err_phase1 = []
    err_outage = []
    cov_outage = []
    err_recovery = []
    st_valid_outage = []
    sun_valid_outage = []

    for step in range(1, 651):  # 0.2 s .. 130 s
        t = step * dt
        q_true = quat_multiply(q_true, quat_from_rotvec(omega_true * dt))
        truth = TruthState(q_body_to_ref=q_true, omega_body_rad_s=omega_true, wheel_momentum_Nms=np.zeros(3))

        in_outage = 40.0 <= t <= 90.0
        # During outage: eclipse disables Sun sensor; ST boresight blinded by Earth/override
        sensors.star_tracker.force_blinded = in_outage
        ref = ReferenceState(
            time_s=t,
            sun_dir_ref=np.array([1.0, 0.0, 0.0]),
            nadir_dir_ref=np.array([0.0, 0.0, -1.0]),
            in_eclipse=in_outage,
        )
        meas = sensors.sample(t, dt, truth, ref)
        mekf.propagate(meas.gyro_omega_rad_s, dt)
        est = mekf.update(meas, ref)

        ake_deg = math.degrees(quat_error_angle_rad(q_true, est.q_est))
        assert np.all(np.isfinite(est.q_est))
        assert np.all(np.isfinite(est.cov_diag))
        assert np.all(est.cov_diag > 0.0)

        if 30.0 <= t < 40.0:
            err_phase1.append(ake_deg)
        elif in_outage:
            err_outage.append(ake_deg)
            cov_outage.append(float(np.sum(est.cov_diag[:3])))
            st_valid_outage.append(meas.star_tracker_valid)
            sun_valid_outage.append(meas.sun_valid)
        elif t >= 110.0:
            err_recovery.append(ake_deg)

    # Phase 1: converged tightly before outage
    assert float(np.mean(err_phase1)) < 0.05
    # Phase 2: zero aiding updates during outage, smooth covariance growth, bounded coasting error
    assert not any(st_valid_outage)
    assert not any(sun_valid_outage)
    assert cov_outage[-1] > cov_outage[0]
    assert float(np.max(err_outage)) < 0.25
    # Phase 3: rapid re-convergence and accurate bias estimation
    assert float(np.mean(err_recovery)) < 0.05
    bias_err_deg_hr = np.rad2deg(np.linalg.norm(mekf.gyro_bias_rad_s - true_bias_rad_s)) * 3600.0
    assert bias_err_deg_hr < 5.0


# ---------------------------------------------------------------------------
# (d) MTQ cross-product momentum unloading
# ---------------------------------------------------------------------------


def test_mtq_unloading_reduces_wheel_momentum_when_b_non_collinear() -> None:
    """MTQ cross-product law removes wheel momentum perpendicular to B while holding attitude."""
    # Unit-level directionality check
    h_curr = np.array([1.0, -0.5, 0.2])
    b_body = np.array([0.0, 0.0, 4.0e-5])
    m_cmd = mtq_momentum_unloading_law(h_curr, b_body, gain_k=0.05)
    tau_mtq = np.cross(m_cmd, b_body)
    # Torque opposes excess momentum components perpendicular to B, zero along B
    assert tau_mtq[0] < 0.0
    assert tau_mtq[1] > 0.0
    assert abs(tau_mtq[2]) < 1e-15

    # Collinear B produces zero dipole
    m_collinear = mtq_momentum_unloading_law(np.array([0.0, 0.0, 1.0]), b_body, gain_k=0.05)
    assert np.allclose(m_collinear, 0.0, atol=1e-15)

    # Full closed-loop simulation: hold identity attitude while unloading stored wheel momentum
    inertia = np.diag([10.0, 12.0, 8.0])
    wheel_bank = ReactionWheelBankPlant(
        max_torque_Nm=np.full(3, 0.1),
        max_momentum_Nms=np.full(3, 4.0),
        viscous_friction_Nms_rad=np.zeros(3),
        coulomb_friction_Nm=np.zeros(3),
    )
    mtq_bank = MagnetorquerBank(max_dipole_Am2=(30.0, 30.0, 30.0))
    hw0 = np.array([0.25, -0.20, 0.15], dtype=float)
    truth0 = TruthState(
        q_body_to_ref=np.array([0.0, 0.0, 0.0, 1.0]),
        omega_body_rad_s=np.zeros(3),
        wheel_momentum_Nms=hw0,
        mode=AOCSMode.FINE_NADIR.value,
    )
    config = ClosedLoopConfig(
        inertia_kgm2=inertia,
        dt_sim_s=0.2,
        initial_mode=AOCSMode.FINE_NADIR.value,
        use_mode_machine=False,
        use_estimator=False,
        enable_control=True,
        enable_mtq_unloading=True,
        unload_gain_k=0.05,
    )

    # Rotating non-collinear magnetic field allows full 3-axis unloading
    w_b = 2.0 * math.pi / 400.0

    def ref_fn(t: float) -> ReferenceState:
        b_ref = np.array(
            [
                3.0e-5 * math.cos(w_b * t),
                3.0e-5 * math.sin(w_b * t),
                3.0e-5 * math.cos(0.5 * w_b * t + 0.3),
            ],
            dtype=float,
        )
        return ReferenceState(time_s=t, b_field_ref_T=b_ref)

    time_grid = np.linspace(0.0, 300.0, 301)
    result = run_closed_loop_simulation(
        time_grid,
        ref_fn,
        truth0,
        config,
        wheel_bank=wheel_bank,
        mtq_bank=mtq_bank,
        include_wheel_friction=False,
    )

    h_init_norm = float(np.linalg.norm(hw0))
    h_final_norm = float(np.linalg.norm(result.wheel_momentum_Nms[-1]))
    assert h_final_norm < 0.35 * h_init_norm
    # Attitude stays tightly held during unloading
    assert float(np.rad2deg(np.max(result.ape_rad))) < 0.5


# ---------------------------------------------------------------------------
# (e) Mode state machine transitions: DETUMBLE -> SAFE_SUN_ACQ -> FINE_NADIR
# ---------------------------------------------------------------------------


def test_mode_machine_unit_transitions_and_fdir_guards() -> None:
    """State machine enforces dwell times and handles nominal, unload, SoC, and FDIR guards."""
    th = ModeThresholds(
        detumble_exit_rate_deg_s=0.5,
        detumble_dwell_s=5.0,
        sun_acq_exit_error_deg=10.0,
        sun_acq_exit_rate_deg_s=0.5,
        sun_acq_dwell_s=5.0,
        rw_saturation_enter_fraction=0.80,
        rw_saturation_exit_fraction=0.30,
        unload_dwell_s=4.0,
        fault_recovery_dwell_s=6.0,
    )
    fsm = AOCSModeMachine(initial_mode=AOCSMode.DETUMBLE, thresholds=th)

    # Rate low for only 4 s (< 5 s dwell) must stay in DETUMBLE
    assert fsm.update(ModeSignals(time_s=0.0, body_rate_deg_s=0.3, pointing_error_deg=20.0)) == AOCSMode.DETUMBLE
    assert fsm.update(ModeSignals(time_s=4.0, body_rate_deg_s=0.3, pointing_error_deg=20.0)) == AOCSMode.DETUMBLE
    # Transient rate spike resets dwell timer
    assert fsm.update(ModeSignals(time_s=4.5, body_rate_deg_s=0.8, pointing_error_deg=20.0)) == AOCSMode.DETUMBLE
    assert fsm.update(ModeSignals(time_s=5.0, body_rate_deg_s=0.2, pointing_error_deg=20.0)) == AOCSMode.DETUMBLE
    assert fsm.update(ModeSignals(time_s=9.5, body_rate_deg_s=0.2, pointing_error_deg=20.0)) == AOCSMode.DETUMBLE
    # At t=10.0 s (5 s continuous dwell since t=5.0), enter SAFE_SUN_ACQ
    assert fsm.update(ModeSignals(time_s=10.0, body_rate_deg_s=0.2, pointing_error_deg=2.0)) == AOCSMode.SAFE_SUN_ACQ

    # Hold sun error <= 10 deg, rate <= 0.5 deg/s, ST valid, pointing error <= 5 deg for 5 s -> FINE_NADIR
    assert fsm.update(
        ModeSignals(time_s=11.0, body_rate_deg_s=0.1, pointing_error_deg=2.0, sun_error_deg=3.0)
    ) == AOCSMode.SAFE_SUN_ACQ
    assert fsm.update(
        ModeSignals(time_s=16.0, body_rate_deg_s=0.1, pointing_error_deg=2.0, sun_error_deg=3.0)
    ) == AOCSMode.FINE_NADIR

    # RW saturation triggers MOMENTUM_UNLOAD, then returns to FINE_NADIR after unload dwell
    assert fsm.update(
        ModeSignals(time_s=17.0, body_rate_deg_s=0.05, pointing_error_deg=0.5, rw_saturation_fraction=0.85)
    ) == AOCSMode.MOMENTUM_UNLOAD
    assert fsm.update(
        ModeSignals(time_s=18.0, body_rate_deg_s=0.05, pointing_error_deg=0.5, rw_saturation_fraction=0.25)
    ) == AOCSMode.MOMENTUM_UNLOAD
    assert fsm.update(
        ModeSignals(time_s=22.0, body_rate_deg_s=0.05, pointing_error_deg=0.5, rw_saturation_fraction=0.25)
    ) == AOCSMode.FINE_NADIR

    # Low SoC triggers SAFE_SUN_ACQ
    assert fsm.update(
        ModeSignals(time_s=23.0, body_rate_deg_s=0.05, pointing_error_deg=0.5, battery_soc=0.15)
    ) == AOCSMode.SAFE_SUN_ACQ

    # FDIR fault forces SAFE_FAULT and recovers to SAFE_SUN_ACQ after recovery dwell
    assert fsm.update(
        ModeSignals(time_s=24.0, body_rate_deg_s=0.1, pointing_error_deg=1.0, fault_active=True)
    ) == AOCSMode.SAFE_FAULT
    assert fsm.update(
        ModeSignals(time_s=25.0, body_rate_deg_s=0.1, pointing_error_deg=1.0, fault_active=False)
    ) == AOCSMode.SAFE_FAULT
    assert fsm.update(
        ModeSignals(time_s=31.0, body_rate_deg_s=0.1, pointing_error_deg=1.0, fault_active=False)
    ) == AOCSMode.SAFE_SUN_ACQ


def test_closed_loop_mode_transition_detumble_to_sun_acq_to_fine_nadir() -> None:
    """End-to-end 6-DOF closed-loop simulation transitions DETUMBLE -> SAFE_SUN_ACQ -> FINE_NADIR."""
    inertia = np.diag([0.8, 1.0, 0.7])
    truth0 = TruthState(
        q_body_to_ref=quat_from_rotvec(np.deg2rad([20.0, -15.0, 10.0])),
        omega_body_rad_s=np.deg2rad(np.array([2.2, -1.6, 1.4], dtype=float)),
        wheel_momentum_Nms=np.zeros(3),
        mode=AOCSMode.DETUMBLE.value,
    )
    thresholds = ModeThresholds(
        detumble_exit_rate_deg_s=0.5,
        detumble_dwell_s=4.0,
        sun_acq_exit_error_deg=10.0,
        sun_acq_exit_rate_deg_s=0.5,
        sun_acq_dwell_s=4.0,
        coarse_nadir_exit_error_deg=5.0,
        coarse_nadir_exit_rate_deg_s=0.3,
        coarse_nadir_dwell_s=4.0,
    )
    fsm = AOCSModeMachine(initial_mode=AOCSMode.DETUMBLE, thresholds=thresholds)
    mtq_bank = MagnetorquerBank(max_dipole_Am2=(15.0, 15.0, 15.0))
    wheel_bank = ReactionWheelBankPlant(
        max_torque_Nm=np.full(3, 0.1),
        max_momentum_Nms=np.full(3, 4.0),
    )
    sensors = SensorSuite(
        star_tracker=StarTrackerModel(
            nea_cross_boresight_arcsec=5.0,
            boresight_body=(0.0, 0.0, 1.0),
            max_rate_deg_s=5.0,
        ),
        sun_sensor=SunSensorModel(full_sky_coverage=True, noise_deg=0.2),
        seed=7,
    )
    config = ClosedLoopConfig(
        inertia_kgm2=inertia,
        dt_sim_s=0.2,
        initial_mode=AOCSMode.DETUMBLE.value,
        use_mode_machine=True,
        use_estimator=True,
        enable_control=True,
        bdot_gain_k=1.5e7,
        sun_pointing_body_axis=(1.0, 0.0, 0.0),
    )

    w_mag = 2.0 * math.pi / 240.0

    def ref_fn(t: float) -> ReferenceState:
        b_ref = np.array(
            [
                3.0e-5 * math.cos(w_mag * t),
                2.5e-5 * math.sin(w_mag * t),
                3.5e-5 * math.cos(0.5 * w_mag * t + 0.5),
            ],
            dtype=float,
        )
        return ReferenceState(
            time_s=t,
            q_target_body_to_ref=np.array([0.0, 0.0, 0.0, 1.0]),
            b_field_ref_T=b_ref,
            sun_dir_ref=np.array([1.0, 0.0, 0.0]),
            nadir_dir_ref=np.array([0.0, 0.0, -1.0]),
        )

    time_grid = np.linspace(0.0, 360.0, 361)
    result = run_closed_loop_simulation(
        time_grid,
        ref_fn,
        truth0,
        config,
        sensors=sensors,
        wheel_bank=wheel_bank,
        mtq_bank=mtq_bank,
        mode_machine=fsm,
    )

    visited = [result.mode_history[0]]
    for m in result.mode_history[1:]:
        if m != visited[-1]:
            visited.append(m)

    assert visited[0] == AOCSMode.DETUMBLE.value
    assert AOCSMode.SAFE_SUN_ACQ.value in visited
    assert visited[-1] == AOCSMode.FINE_NADIR.value
    assert visited.index(AOCSMode.DETUMBLE.value) < visited.index(AOCSMode.SAFE_SUN_ACQ.value)
    assert visited.index(AOCSMode.SAFE_SUN_ACQ.value) < visited.index(AOCSMode.FINE_NADIR.value)
    assert math.degrees(float(result.ape_rad[-1])) < 0.5


# ---------------------------------------------------------------------------
# Additional coverage: actuators, controllers, sensor latency, determinism
# ---------------------------------------------------------------------------


def test_actuator_limits_rcs_mib_and_from_wheels() -> None:
    """Verify RW factory, torque/momentum clipping, and RCS MIB + propellant depletion."""
    wheels = [
        ReactionWheel(name="RWX", axis=[1.0, 0.0, 0.0], max_torque_Nm=0.05, max_momentum_Nms=2.0),
        ReactionWheel(name="RWY", axis=[0.0, 1.0, 0.0], max_torque_Nm=0.05, max_momentum_Nms=2.0),
        ReactionWheel(name="RWZ", axis=[0.0, 0.0, 1.0], max_torque_Nm=0.05, max_momentum_Nms=2.0),
    ]
    bank = ReactionWheelBankPlant.from_wheels(wheels)
    assert bank.n_wheels == 3

    # Torque clipping
    tau_rw, hw_dot, tau_motor = bank.compute_wheel_derivatives(
        np.array([1.0, 0.0, 0.0]), np.zeros(3), include_friction=False
    )
    assert np.allclose(tau_motor, [-0.05, 0.0, 0.0])
    assert np.allclose(tau_rw, [0.05, 0.0, 0.0])
    assert np.allclose(hw_dot, [-0.05, 0.0, 0.0])

    # Momentum saturation blocks further acceleration into limit
    tau_rw_sat, hw_dot_sat, _ = bank.compute_wheel_derivatives(
        np.array([-0.04, 0.0, 0.0]), np.array([2.0, 0.0, 0.0]), include_friction=False
    )
    assert hw_dot_sat[0] == 0.0
    assert tau_rw_sat[0] == 0.0

    # RCS MIB deadband, MIB floor, and propellant depletion
    rcs = RCSThrusterBank(max_torque_Nm=0.5, min_impulse_bit_Nms=0.01, isp_s=200.0, moment_arm_m=0.5)
    tau_dead, mdot_dead = rcs.command(np.array([0.002, 0.0, 0.0]), dt_s=1.0, propellant_kg=1.0)
    assert np.allclose(tau_dead, 0.0) and mdot_dead == 0.0

    tau_mib, mdot_mib = rcs.command(np.array([0.006, 0.0, 0.0]), dt_s=1.0, propellant_kg=1.0)
    assert math.isclose(tau_mib[0], 0.01, rel_tol=1e-9)
    assert mdot_mib > 0.0

    tau_empty, mdot_empty = rcs.command(np.array([0.2, 0.0, 0.0]), dt_s=1.0, propellant_kg=0.0)
    assert np.allclose(tau_empty, 0.0) and mdot_empty == 0.0


def test_star_tracker_latency_and_deterministic_simulation() -> None:
    """Star tracker respects latency delay and seeded simulations are bitwise reproducible."""
    st = StarTrackerModel(update_rate_hz=10.0, latency_s=0.3, nea_cross_boresight_arcsec=1.0)
    rng = np.random.default_rng(99)
    truth = TruthState(
        q_body_to_ref=np.array([0.0, 0.0, 0.0, 1.0]),
        omega_body_rad_s=np.zeros(3),
        wheel_momentum_Nms=np.zeros(3),
    )
    ref = ReferenceState(time_s=0.0, sun_dir_ref=np.array([1.0, 0.0, 0.0]), nadir_dir_ref=np.array([0.0, 0.0, -1.0]))
    q0, v0, _ = st.measure(0.0, truth, ref, rng)
    assert q0 is None and not v0
    q2, v2, _ = st.measure(0.2, truth, ref, rng)
    assert q2 is None and not v2
    q3, v3, _ = st.measure(0.3, truth, ref, rng)
    assert q3 is not None and v3

    # Deterministic reproducibility across two runs with identical seed
    time_grid = np.linspace(0.0, 20.0, 41)
    refs = [ReferenceState(time_s=float(t)) for t in time_grid]
    truth_init = TruthState(
        q_body_to_ref=quat_from_rotvec(np.deg2rad([12.0, -8.0, 5.0])),
        omega_body_rad_s=np.zeros(3),
        wheel_momentum_Nms=np.zeros(3),
        mode=AOCSMode.FINE_NADIR.value,
    )
    cfg = ClosedLoopConfig(seed=31415, dt_sim_s=0.2, use_mode_machine=False)
    res1 = run_closed_loop_simulation(time_grid, refs, truth_init, cfg)
    res2 = run_closed_loop_simulation(time_grid, refs, truth_init, cfg)

    assert np.array_equal(res1.q_true, res2.q_true)
    assert np.array_equal(res1.q_est, res2.q_est)
    assert np.array_equal(res1.ape_rad, res2.ape_rad)
    assert res1.ape_rad[-1] < res1.ape_rad[0]
    assert np.all(res1.rpe_rad >= 0.0)


def test_eigenaxis_slew_and_fine_pointing_pid_lqr() -> None:
    """Eigenaxis slew rate-limiting and LQR/PID fine controllers reduce attitude error."""
    inertia = np.diag([10.0, 12.0, 8.0])
    q_err = quat_from_rotvec(np.deg2rad([30.0, 0.0, 0.0]))
    q_tgt = np.array([0.0, 0.0, 0.0, 1.0])

    tau_slew = eigenaxis_slew_controller(
        q_err,
        np.zeros(3),
        q_tgt,
        np.zeros(3),
        inertia,
        max_slew_rate_rad_s=math.radians(2.0),
        max_torque_Nm=0.2,
    )
    assert tau_slew[0] < 0.0
    assert abs(tau_slew[0]) <= 0.2 + 1e-12

    tau_lqr, int_lqr = fine_pointing_pid_lqr(
        q_err, np.zeros(3), q_tgt, np.zeros(3), inertia, mode="lqr", dt_s=0.1
    )
    tau_pid, int_pid = fine_pointing_pid_lqr(
        q_err, np.zeros(3), q_tgt, np.zeros(3), inertia, mode="pid", dt_s=0.1
    )
    assert tau_lqr[0] < 0.0
    assert tau_pid[0] < 0.0
    assert int_lqr[0] > 0.0 and int_pid[0] > 0.0
