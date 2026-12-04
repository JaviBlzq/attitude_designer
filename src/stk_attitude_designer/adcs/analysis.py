"""Single deterministic preliminary-ADCS computation pipeline."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from contextvars import ContextVar

import numpy as np

from ..domain.solution import AttitudeSolution, Severity
from .allocation import PreparedWheelAllocation, allocate_wheel_torque
from .config import AdcsConfig, AnalysisFidelity
from .disturbance import disturbance_torque
from .kinematics_input import AdcsKinematics
from .payload import analyze_payload
from .pointing import jitter_proxy, pointing_budget
from .power import power_proxy
from .rigid_body import required_body_torque
from .solution import AdcsEvent, AdcsEventType, AdcsSolution
from .validation import actuator_events, limiting_constraint
from .wheel_dynamics import integrate_wheel_states

logger = logging.getLogger(__name__)


_mission_context = ContextVar("mission_adcs_context", default=(None, None))


@contextmanager
def mission_adcs_context(geometry, sensor):
    """Supply geometry through the existing FMC feasibility callback."""
    token = _mission_context.set((geometry, sensor))
    try:
        yield
    finally:
        _mission_context.reset(token)


def _duty(time: np.ndarray, mask: np.ndarray) -> float:
    duration = float(time[-1] - time[0])
    return float(np.trapezoid(mask.astype(float), time) / duration) if duration > 0 else 0.0


def _interval_duration(intervals: tuple[tuple[float, float], ...]) -> float:
    return float(sum(end - start for start, end in intervals))


def _estimated_saturation_time(
    time: np.ndarray, momentum: np.ndarray, wheel_torque: np.ndarray, limits: np.ndarray
) -> float | None:
    estimates: list[float] = []
    elapsed = float(time[-1] - time[0])
    for j in range(momentum.shape[1]):
        average_rate = float(np.trapezoid(wheel_torque[:, j], time) / max(elapsed, 1e-12))
        if abs(average_rate) < 1e-12:
            continue
        current = float(momentum[-1, j])
        target = np.sign(average_rate) * limits[j]
        remaining = (target - current) / average_rate
        if remaining >= 0:
            estimates.append(float(time[-1] + remaining))
    return min(estimates) if estimates else None


def analyze_adcs(
    attitude: AttitudeSolution | AdcsKinematics,
    config: AdcsConfig,
    boresight_axis: str = "+Z",
    *,
    orbit_series=None,
    mission_geometry=None,
    sensor=None,
    prepared_allocation: PreparedWheelAllocation | None = None,
    prepared_off_nadir_deg: np.ndarray | None = None,
) -> AdcsSolution:
    """Consume an existing attitude result and add preliminary dynamics."""
    if isinstance(attitude, AdcsKinematics):
        prepared_off_nadir_deg = attitude.off_nadir_deg
    inertia = config.effective_inertia().matrix()
    if not config.wheels:
        raise ValueError("At least three reaction wheels must be configured")
    if not 0 <= config.warning_margin_fraction < 1:
        raise ValueError("Actuator warning margin must be in [0, 1)")
    if config.desaturation.enabled and not (
        0 <= config.desaturation.target_fraction < config.desaturation.threshold_fraction <= 1
    ):
        raise ValueError("Unload target must be below its threshold and both must be in [0, 1]")
    for wheel in config.wheels:
        if (
            min(
                wheel.max_torque_Nm,
                wheel.max_momentum_Nms,
                wheel.max_speed_rpm,
                wheel.wheel_inertia_kgm2,
                wheel.torque_derating_factor,
                wheel.allocation_weight,
            )
            <= 0
        ):
            raise ValueError(f"{wheel.name}: wheel limits and inertia must be positive")
    body_torque = required_body_torque(
        inertia, attitude.body_rate_deg_s, attitude.body_accel_deg_s2
    )
    geometry = mission_geometry
    if geometry is None:
        geometry, sensor = _mission_context.get()
    environment = ()
    solar = {}
    keepout = None
    disturbance = disturbance_torque(attitude.time_s, config.disturbance)
    orbit = geometry.orbit if geometry is not None else orbit_series
    if orbit is not None:
        from scipy.spatial.transform import Rotation

        from ..environment.space_environment import SpaceEnvironmentModel
        from ..geometry.keepout import evaluate_keepout_cones
        from ..pointing.composer import body_to_teme_matrices
        from .disturbance import compute_physics_disturbance_torques

        if not np.array_equal(orbit.time_s, attitude.time_s):
            raise ValueError("Orbit and attitude must use the same time grid")
        if geometry is None and isinstance(attitude, AdcsKinematics):
            raise ValueError("Mission geometry is required for rate-only attitude inputs")
        body_to_vvlh = (
            geometry.body_to_vvlh
            if geometry is not None
            else Rotation.from_quat(attitude.quaternion_stk).inv().as_matrix()
        )
        frames = body_to_teme_matrices(orbit, body_to_vvlh)
        model = SpaceEnvironmentModel()
        environment = tuple(
            model.evaluate(*sample)
            for sample in zip(orbit.datetime_utc, orbit.r_teme_m, orbit.v_teme_m_s, orbit.r_ecef_m)
        )
        sun = np.array([sample.sun_dir_eci for sample in environment])
        solar = {
            "sun_dir_body": np.einsum("nji,nj->ni", frames, sun),
            "eclipse_fraction": [s.shadow_fraction for s in environment],
            "solar_panel_area_m2": config.solar_panel_area_m2,
            "solar_efficiency": config.solar_efficiency,
            "initial_soc": config.initial_soc,
            "battery_capacity_Wh": config.battery_capacity_Wh,
        }
        if sensor is not None and sensor.enabled:
            keepout = evaluate_keepout_cones(
                attitude.time_s,
                sensor.r_sensor_to_body[:, 2],
                {"sun": sun, "earth": -orbit.r_teme_m},
                {"sun": 35.0, "earth": 0.0},
                body_to_inertial=frames,
                earth_angular_radius_deg=np.rad2deg(
                    np.arcsin(np.clip(6378137.0 / np.linalg.norm(orbit.r_teme_m, axis=1), 0, 1))
                ),
            )
        if config.disturbance.mode == "physics":
            disturbance = np.array(
                [
                    compute_physics_disturbance_torques(
                        config.disturbance, sample, r, frame.T, inertia
                    )
                    for sample, r, frame in zip(environment, orbit.r_teme_m, frames)
                ]
            )

    total_required = body_torque + disturbance
    wheel_torque, diagnostics = allocate_wheel_torque(
        total_required, config.wheels, prepared=prepared_allocation
    )
    momentum, speed, desat_active, unload = integrate_wheel_states(
        attitude.time_s, wheel_torque, config.wheels, config.desaturation
    )

    if environment and (
        config.disturbance.mode == "physics" or config.fidelity == AnalysisFidelity.CLOSED_LOOP_AOCS
    ):
        wheel_axes = np.array([wheel.unit_axis for wheel in config.wheels])
        body_torque = required_body_torque(
            inertia, attitude.body_rate_deg_s, attitude.body_accel_deg_s2, momentum @ wheel_axes
        )
        total_required = body_torque + disturbance
        wheel_torque, diagnostics = allocate_wheel_torque(
            total_required, config.wheels, prepared=prepared_allocation
        )
        momentum, speed, desat_active, unload = integrate_wheel_states(
            attitude.time_s, wheel_torque, config.wheels, config.desaturation
        )

    torque_limits = np.asarray([wheel.effective_max_torque_Nm for wheel in config.wheels])
    momentum_limits = np.asarray([wheel.max_momentum_Nms for wheel in config.wheels])
    speed_limits = np.asarray([wheel.max_speed_rpm for wheel in config.wheels])
    torque_margin = 1.0 - np.abs(wheel_torque) / torque_limits[None, :]
    momentum_margin = 1.0 - np.abs(momentum) / momentum_limits[None, :]
    speed_margin = 1.0 - np.abs(speed) / speed_limits[None, :]

    jitter = jitter_proxy(speed, wheel_torque, config.wheels, config.jitter)
    payload = analyze_payload(
        attitude,
        config.settling,
        config.payload,
        jitter,
        boresight_axis,
        prepared_off_nadir_deg,
    )
    payload_active = (
        payload.exposure_start_valid
        if config.payload.enabled
        else np.zeros(len(attitude.time_s), dtype=bool)
    )
    power_result = power_proxy(
        attitude.time_s,
        speed,
        wheel_torque,
        config.wheels,
        payload.stable,
        payload_active,
        config.power,
        **solar,
    )
    if solar:
        power, energy_Wh = power_result["total_power_W"], power_result["energy_Wh"]
    else:
        power, energy_Wh = power_result
    closed_loop = None
    if config.fidelity == AnalysisFidelity.CLOSED_LOOP_AOCS:
        from scipy.spatial.transform import Rotation

        from .closed_loop import (
            ReactionWheelBankPlant,
            ReferenceState,
            TruthState,
            run_closed_loop_simulation,
        )

        quaternions = (
            Rotation.from_matrix(frames).as_quat()
            if environment
            else Rotation.from_quat(attitude.quaternion_stk).inv().as_quat()
        )
        references = []
        for i, t in enumerate(attitude.time_s):
            vectors = (
                {
                    "b_field_ref_T": environment[i].b_field_eci_T,
                    "sun_dir_ref": sun[i],
                    "nadir_dir_ref": -orbit.r_teme_m[i],
                    "in_eclipse": environment[i].shadow_fraction > 0.5,
                    "battery_soc": power_result["soc"][i],
                }
                if environment
                else {}
            )
            references.append(
                ReferenceState(
                    t,
                    quaternions[i],
                    np.deg2rad(attitude.body_rate_deg_s[i]),
                    np.deg2rad(attitude.body_accel_deg_s2[i]),
                    external_torque_body_Nm=disturbance[i],
                    **vectors,
                )
            )
        initial = TruthState(
            quaternions[0],
            references[0].omega_target_body_rad_s,
            momentum[0, [wheel.enabled for wheel in config.wheels]],
            mode=config.closed_loop.initial_mode,
        )
        closed_loop = run_closed_loop_simulation(
            attitude.time_s,
            references,
            initial,
            config.closed_loop,
            wheel_bank=ReactionWheelBankPlant.from_wheels(config.wheels),
        )

    events, violations = actuator_events(
        attitude.time_s,
        wheel_torque,
        momentum,
        speed,
        config.wheels,
        config.warning_margin_fraction,
        config.strict_actuator_limits,
    )
    extra_events: list[AdcsEvent] = []
    if not diagnostics.controllable:
        controllability_event = AdcsEvent(
            AdcsEventType.CONTROLLABILITY_LOSS,
            float(attitude.time_s[0]),
            f"Reaction-wheel system cannot provide 3-axis control (rank {diagnostics.rank}/3, "
            f"{diagnostics.enabled_count} enabled wheels)",
            Severity.ERROR,
        )
        extra_events.append(controllability_event)
        violations = (*violations, controllability_event)
        torque_margin = np.full_like(wheel_torque, -1.0)
        momentum_margin = np.full_like(momentum, -1.0)
        speed_margin = np.full_like(speed, -1.0)

    if diagnostics.condition_number > 100:
        extra_events.append(
            AdcsEvent(
                AdcsEventType.POOR_CONDITIONING,
                float(attitude.time_s[0]),
                f"Wheel allocation is poorly conditioned (condition number "
                f"{diagnostics.condition_number:.3g})",
                Severity.WARNING,
            )
        )
    unload_starts = np.flatnonzero(desat_active & ~np.r_[False, desat_active[:-1]])
    extra_events.extend(
        AdcsEvent(
            AdcsEventType.MOMENTUM_UNLOAD,
            float(attitude.time_s[index]),
            "Automatic preliminary momentum unload begins",
            Severity.INFO,
        )
        for index in unload_starts
    )
    all_events = tuple(sorted((*events, *extra_events), key=lambda event: event.time_s))
    warnings = tuple(event.message for event in all_events if event.severity == Severity.WARNING)
    torque_norm = np.linalg.norm(total_required, axis=1)
    usable_duration = _interval_duration(payload.usable_intervals)
    exposure_duration = _interval_duration(payload.exposure_intervals)
    enabled_indices = [i for i, wheel in enumerate(config.wheels) if wheel.enabled]
    enabled_margin = (
        np.ix_(np.arange(len(attitude.time_s)), enabled_indices) if enabled_indices else None
    )
    limit = limiting_constraint(
        torque_margin, speed_margin, momentum_margin, config.wheels, attitude.time_s
    )

    peak_wheel_torque = (
        float(np.max(np.abs(wheel_torque[:, enabled_indices]))) if enabled_indices else 0.0
    )
    peak_wheel_speed = float(np.max(np.abs(speed[:, enabled_indices]))) if enabled_indices else 0.0
    peak_wheel_momentum = (
        float(np.max(np.abs(momentum[:, enabled_indices]))) if enabled_indices else 0.0
    )

    if not diagnostics.controllable:
        min_torque_margin = -1.0
        min_speed_margin = -1.0
        min_momentum_margin = -1.0
        min_actuator_margin = -1.0
    elif enabled_margin is not None:
        min_torque_margin = float(np.min(torque_margin[enabled_margin]))
        min_speed_margin = float(np.min(speed_margin[enabled_margin]))
        min_momentum_margin = float(np.min(momentum_margin[enabled_margin]))
        min_actuator_margin = float(min(min_torque_margin, min_speed_margin, min_momentum_margin))
    else:
        min_torque_margin = -1.0
        min_speed_margin = -1.0
        min_momentum_margin = -1.0
        min_actuator_margin = -1.0

    summary: dict[str, object] = {
        "controllable": diagnostics.controllable,
        "peak_body_rate_deg_s": float(np.max(np.linalg.norm(attitude.body_rate_deg_s, axis=1))),
        "peak_body_accel_deg_s2": float(np.max(np.linalg.norm(attitude.body_accel_deg_s2, axis=1))),
        "peak_body_torque_Nm": float(np.max(torque_norm)),
        "rms_body_torque_Nm": float(np.sqrt(np.mean(torque_norm**2))),
        "integrated_absolute_torque_Nms": float(np.trapezoid(torque_norm, attitude.time_s)),
        "peak_wheel_torque_Nm": peak_wheel_torque,
        "peak_wheel_speed_rpm": peak_wheel_speed,
        "peak_wheel_momentum_Nms": peak_wheel_momentum,
        "minimum_torque_margin_fraction": min_torque_margin,
        "minimum_speed_margin_fraction": min_speed_margin,
        "minimum_momentum_margin_fraction": min_momentum_margin,
        "minimum_actuator_margin_fraction": min_actuator_margin,
        "wheel_count": len(config.wheels),
        "enabled_wheel_count": diagnostics.enabled_count,
        "allocation_rank": diagnostics.rank,
        "allocation_condition_number": diagnostics.condition_number,
        "allocation_redundancy": diagnostics.redundancy,
        "axis_torque_envelope_Nm": diagnostics.axis_torque_envelope_Nm.tolist(),
        "rw_sizing": {
            "peak_torque_Nm": peak_wheel_torque,
            "peak_momentum_Nms": peak_wheel_momentum,
            "peak_speed_rpm": peak_wheel_speed,
            "margin_20": {
                "torque_Nm": peak_wheel_torque * 1.20,
                "momentum_Nms": peak_wheel_momentum * 1.20,
                "speed_rpm": peak_wheel_speed * 1.20,
            },
            "margin_30": {
                "torque_Nm": peak_wheel_torque * 1.30,
                "momentum_Nms": peak_wheel_momentum * 1.30,
                "speed_rpm": peak_wheel_speed * 1.30,
            },
            "recommended_torque_Nm": peak_wheel_torque * (1.0 + config.warning_margin_fraction),
            "recommended_momentum_Nms": peak_wheel_momentum
            * (1.0 + config.warning_margin_fraction),
            "recommended_speed_rpm": peak_wheel_speed * (1.0 + config.warning_margin_fraction),
        },
        "payload_usable_fraction": _duty(attitude.time_s, payload.usable),
        "payload_active_fraction": _duty(attitude.time_s, payload_active),
        "payload_usable_duration_s": usable_duration,
        "payload_window_count": len(payload.usable_intervals),
        "longest_payload_window_s": max((b - a for a, b in payload.usable_intervals), default=0.0),
        "valid_exposure_window_count": len(payload.exposure_intervals),
        "total_acquisition_time_s": exposure_duration,
        "longest_acquisition_window_s": max(
            (b - a for a, b in payload.exposure_intervals), default=0.0
        ),
        "settling_fraction": 1.0 - _duty(attitude.time_s, payload.stable),
        "desaturation_fraction": _duty(attitude.time_s, desat_active),
        "wheel_torque_high_fraction": _duty(
            attitude.time_s,
            np.max(np.abs(wheel_torque) / torque_limits[None, :], axis=1) > 0.8,
        ),
        "wheel_speed_high_fraction": _duty(
            attitude.time_s, np.max(np.abs(speed) / speed_limits[None, :], axis=1) > 0.8
        ),
        "average_power_W": float(
            np.trapezoid(power, attitude.time_s) / (attitude.time_s[-1] - attitude.time_s[0])
        ),
        "peak_power_W": float(np.max(power)),
        "energy_Wh": energy_Wh,
        "estimated_saturation_time_s": _estimated_saturation_time(
            attitude.time_s, momentum, wheel_torque, momentum_limits
        ),
        "limiting_constraint": limit,
        "per_wheel": tuple(
            {
                "name": wheel.name,
                "enabled": wheel.enabled,
                "peak_torque_Nm": float(np.max(np.abs(wheel_torque[:, j]))),
                "peak_momentum_Nms": float(np.max(np.abs(momentum[:, j]))),
                "peak_abs_rpm": float(np.max(np.abs(speed[:, j]))),
                "min_signed_rpm": float(np.min(speed[:, j])),
                "max_signed_rpm": float(np.max(speed[:, j])),
                "torque_usage": float(np.max(np.abs(wheel_torque[:, j])) / torque_limits[j]),
                "momentum_usage": float(np.max(np.abs(momentum[:, j])) / momentum_limits[j]),
                "rpm_usage": float(np.max(np.abs(speed[:, j])) / speed_limits[j]),
                "minimum_torque_margin_fraction": float(np.min(torque_margin[:, j])),
                "minimum_momentum_margin_fraction": float(np.min(momentum_margin[:, j])),
                "minimum_rpm_margin_fraction": float(np.min(speed_margin[:, j])),
            }
            for j, wheel in enumerate(config.wheels)
        ),
        **pointing_budget(config.pointing),
    }
    result = AdcsSolution(
        attitude.time_s,
        body_torque,
        disturbance,
        total_required,
        wheel_torque,
        momentum,
        speed,
        torque_margin,
        momentum_margin,
        speed_margin,
        payload.stable,
        payload.usable,
        payload.exposure_start_valid,
        jitter,
        power,
        desat_active,
        unload,
        payload.off_nadir_deg,
        tuple(wheel.name for wheel in config.wheels),
        payload.usable_intervals,
        payload.exposure_intervals,
        all_events,
        warnings,
        violations,
        summary,
        environment,
        power_result if solar else None,
        keepout,
        closed_loop,
    )
    result.validate_arrays()
    return result


def wheel_requirements_estimate(
    attitude: AttitudeSolution,
    config: AdcsConfig,
    margin_fraction: float = 0.30,
) -> dict[str, object]:
    """Estimate required and recommended reaction wheel sizing from attitude kinematics and inertia."""
    inertia = config.effective_inertia().matrix()
    body_torque = required_body_torque(
        inertia, attitude.body_rate_deg_s, attitude.body_accel_deg_s2
    )
    disturbance = disturbance_torque(attitude.time_s, config.disturbance)
    total_required = body_torque + disturbance
    wheel_torque, diag = allocate_wheel_torque(total_required, config.wheels)
    momentum, speed, _, _ = integrate_wheel_states(
        attitude.time_s, wheel_torque, config.wheels, config.desaturation
    )
    enabled_indices = [i for i, w in enumerate(config.wheels) if w.enabled]
    indices = enabled_indices if enabled_indices else list(range(len(config.wheels)))
    peak_torque = float(np.max(np.abs(wheel_torque[:, indices]))) if len(wheel_torque) else 0.0
    peak_momentum = float(np.max(np.abs(momentum[:, indices]))) if len(momentum) else 0.0
    peak_speed = float(np.max(np.abs(speed[:, indices]))) if len(speed) else 0.0
    margin_f = max(0.0, float(margin_fraction))
    return {
        "controllable": diag.controllable,
        "rank": diag.rank,
        "condition_number": diag.condition_number,
        "peak_torque_Nm": peak_torque,
        "peak_momentum_Nms": peak_momentum,
        "peak_speed_rpm": peak_speed,
        "margin_20": {
            "torque_Nm": peak_torque * 1.20,
            "momentum_Nms": peak_momentum * 1.20,
            "speed_rpm": peak_speed * 1.20,
        },
        "margin_30": {
            "torque_Nm": peak_torque * 1.30,
            "momentum_Nms": peak_momentum * 1.30,
            "speed_rpm": peak_speed * 1.30,
        },
        "custom_margin": {
            "margin_fraction": margin_f,
            "torque_Nm": peak_torque * (1.0 + margin_f),
            "momentum_Nms": peak_momentum * (1.0 + margin_f),
            "speed_rpm": peak_speed * (1.0 + margin_f),
        },
    }
