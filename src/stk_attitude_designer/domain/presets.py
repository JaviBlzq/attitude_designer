"""Standard spacecraft attitude profile presets for rapid mission design."""

from __future__ import annotations

from .maneuvers import (
    Axis,
    DefineBy,
    HoldManeuver,
    InitialPosition,
    Maneuver,
    ProfileKind,
    RepeatMode,
    ScanManeuver,
    SlewManeuver,
    TimingMode,
)
from .project import Project, ProjectConfig


def create_preset_nadir_hold() -> HoldManeuver:
    return HoldManeuver("Nadir Hold", duration_s=120.0)


def create_preset_slew_hold_return() -> list[Maneuver]:
    outbound = create_preset_30deg_slew()
    outbound.name = "Slew to Target"
    inbound = create_preset_30deg_slew()
    inbound.name = "Return to Nadir"
    inbound.start_time_s = 45.0
    inbound.target_roll_deg = 0.0
    return [outbound, HoldManeuver("Target Hold", 30.0, duration_s=10.0, roll_deg=30.0), inbound]


def create_preset_target_dwell() -> list[Maneuver]:
    slew = create_preset_30deg_slew()
    slew.target_roll_deg = 15.0
    slew.name = "Acquire Target"
    return [slew, HoldManeuver("Target Dwell Approximation", 30.0, duration_s=30.0, roll_deg=15.0)]


def create_preset_safe_mode() -> HoldManeuver:
    return HoldManeuver("Safe Mode Hold", duration_s=120.0, roll_deg=0, pitch_deg=0, yaw_deg=0)


def create_preset_sun_pointing() -> HoldManeuver:
    return HoldManeuver(
        "Sun Pointing Placeholder", duration_s=120.0, roll_deg=0, pitch_deg=0, yaw_deg=90
    )


def create_preset_momentum_dump() -> HoldManeuver:
    return HoldManeuver("Momentum Dump Sequence", duration_s=120.0)


def create_preset_30deg_slew() -> SlewManeuver:
    """30 deg roll slew (0 -> +30 deg) with S-Curve kinematics."""
    return SlewManeuver(
        name="30° Roll Slew",
        start_time_s=5.0,
        target_roll_deg=30.0,
        target_pitch_deg=0.0,
        target_yaw_deg=0.0,
        axes=["Roll"],
        profile=ProfileKind.S_CURVE,
        timing_mode=TimingMode.CONSTRAINT,
        duration_s=30.0,
        max_rate_deg_s=2.0,
        max_accel_deg_s2=0.3,
        max_jerk_deg_s3=0.1,
    )


def create_preset_ideal_pendulum() -> ScanManeuver:
    """Ideal triangular roll scan -30° <-> +30° repeating the entire simulation at 1°/s."""
    return ScanManeuver(
        name="Ideal Roll Pendulum (±30°)",
        start_time_s=0.0,
        axis=Axis.ROLL,
        min_angle_deg=-30.0,
        max_angle_deg=30.0,
        duration_s=120.0,
        profile=ProfileKind.TRIANGLE,
        repeat_mode=RepeatMode.ENTIRE_SIMULATION,
        define_by=DefineBy.RATE,
        max_rate_deg_s=1.0,
        period_s=120.0,
        initial_position=InitialPosition.CENTER,
        custom_start_deg=0.0,
        initial_direction=1,
    )


def create_preset_realistic_pendulum() -> ScanManeuver:
    """Realistic S-Curve roll scan -30° <-> +30° repeating the entire simulation."""
    return ScanManeuver(
        name="Realistic Roll Pendulum (±30°)",
        start_time_s=0.0,
        axis=Axis.ROLL,
        min_angle_deg=-30.0,
        max_angle_deg=30.0,
        duration_s=120.0,
        profile=ProfileKind.S_CURVE,
        repeat_mode=RepeatMode.ENTIRE_SIMULATION,
        define_by=DefineBy.CONSTRAINTS,
        max_rate_deg_s=1.0,
        max_accel_deg_s2=0.15,
        max_jerk_deg_s3=0.05,
        period_s=130.0,
        initial_position=InitialPosition.CENTER,
        custom_start_deg=0.0,
        initial_direction=1,
    )


def create_preset_eo_across_track() -> ScanManeuver:
    """Earth Observation across-track narrow roll scan (-6° <-> +6°)."""
    return ScanManeuver(
        name="EO Across-Track Scan (±6°)",
        start_time_s=0.0,
        axis=Axis.ROLL,
        min_angle_deg=-6.0,
        max_angle_deg=6.0,
        duration_s=120.0,
        profile=ProfileKind.S_CURVE,
        repeat_mode=RepeatMode.ENTIRE_SIMULATION,
        define_by=DefineBy.CONSTRAINTS,
        max_rate_deg_s=0.8,
        max_accel_deg_s2=0.12,
        max_jerk_deg_s3=0.05,
        period_s=40.0,
        initial_position=InitialPosition.CENTER,
        custom_start_deg=0.0,
        initial_direction=1,
    )


def create_preset_eo_roll_pitch() -> list[Maneuver]:
    """EO combined Roll across-track scan with concurrent Pitch forward motion."""
    roll_scan = ScanManeuver(
        name="EO Roll Scan (±6°)",
        start_time_s=0.0,
        axis=Axis.ROLL,
        min_angle_deg=-6.0,
        max_angle_deg=6.0,
        duration_s=120.0,
        profile=ProfileKind.S_CURVE,
        repeat_mode=RepeatMode.ENTIRE_SIMULATION,
        define_by=DefineBy.CONSTRAINTS,
        max_rate_deg_s=0.8,
        max_accel_deg_s2=0.12,
        max_jerk_deg_s3=0.05,
        period_s=40.0,
        initial_position=InitialPosition.CENTER,
        custom_start_deg=0.0,
        initial_direction=1,
    )
    pitch_motion = ScanManeuver(
        name="EO Pitch FMC (±3°)",
        start_time_s=0.0,
        axis=Axis.PITCH,
        min_angle_deg=-3.0,
        max_angle_deg=3.0,
        duration_s=120.0,
        profile=ProfileKind.SINUSOIDAL,
        repeat_mode=RepeatMode.ENTIRE_SIMULATION,
        define_by=DefineBy.PERIOD,
        period_s=20.0,
        max_rate_deg_s=1.0,
        initial_position=InitialPosition.CENTER,
        custom_start_deg=0.0,
        initial_direction=1,
    )
    return [roll_scan, pitch_motion]


PRESETS = {
    "Nadir Hold": create_preset_nadir_hold,
    "30° Slew (Roll 0 → +30°)": create_preset_30deg_slew,
    "Slew-Hold-Return": create_preset_slew_hold_return,
    "Ideal Pendulum (Roll ±30°, 1°/s, Entire Sim)": create_preset_ideal_pendulum,
    "Realistic Pendulum (Roll ±30° S-Curve, Entire Sim)": create_preset_realistic_pendulum,
    "EO Across-Track Scan (Roll ±6° S-Curve)": create_preset_eo_across_track,
    "EO Roll + Pitch Combined": create_preset_eo_roll_pitch,
    "Target Dwell Approximation": create_preset_target_dwell,
    "Safe Mode Hold": create_preset_safe_mode,
    "Sun Pointing Placeholder": create_preset_sun_pointing,
    "Momentum Dump Sequence": create_preset_momentum_dump,
}


def create_preset_project(name: str) -> Project:
    """Create a full ready-to-simulate Project from a preset name."""
    func = PRESETS.get(name)
    if not func:
        raise KeyError(f"Unknown preset: {name}")
    res = func()
    maneuvers = res if isinstance(res, list) else [res]
    duration = 120.0
    if "Entire Sim" in name or "Pendulum" in name:
        duration = 300.0
    config = ProjectConfig(
        project_name=name.split("(")[0].strip(),
        duration_s=duration,
        calculation_dt_s=0.1,
    )
    project = Project(config=config, maneuvers=maneuvers)
    if name == "Momentum Dump Sequence":
        from ..adcs.config import AnalysisFidelity

        project.adcs.fidelity = AnalysisFidelity.PRELIMINARY_ADCS
        project.adcs.desaturation.enabled = True
        project.adcs.disturbance.enabled = True
        project.adcs.disturbance.constant_Nm = [0.0, 0.001, 0.0]
    return project
