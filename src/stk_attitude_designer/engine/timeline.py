"""Canonical timeline composition engine."""

from __future__ import annotations

import csv
import logging
import typing
from pathlib import Path

import numpy as np

from ..domain.maneuvers import (
    CustomManeuver,
    DefineBy,
    HoldAttitudeSource,
    HoldManeuver,
    InitialPosition,
    Maneuver,
    ProfileKind,
    RepeatMode,
    ScanManeuver,
    SlewManeuver,
    TimingMode,
)
from ..domain.project import ProgramMode, Project
from ..domain.solution import (
    AttitudeSolution,
    EngineeringEvent,
    EventType,
    ResolvedSegment,
    Severity,
)
from ..profiles import (
    BangBangProfile,
    BangCoastBangProfile,
    HalfCosineProfile,
    LinearProfile,
    QuinticProfile,
    SCurveProfile,
)
from ..profiles.base import MotionSample
from .kinematics import body_kinematics
from .overlap import AxisInterval, find_overlaps
from .rotations import unwrap_quaternion_signs, ypr321_to_body_to_reference
from .validation import validate_constraints

logger = logging.getLogger(__name__)

AXIS_INDEX = {"Roll": 0, "Pitch": 1, "Yaw": 2}


def build_time_array(
    duration_s: float, dt_s: float, boundaries: typing.Optional[list[float]] = None
) -> np.ndarray:
    """Build an inclusive stable project time array, adding exact maneuver boundaries."""
    if duration_s <= 0 or dt_s <= 0:
        raise ValueError("Duration and dt must be positive")
    count = int(np.floor(duration_s / dt_s + 1e-12))
    base = np.arange(count + 1, dtype=float) * dt_s
    if base[-1] < duration_s - 1e-12:
        base = np.append(base, duration_s)
    else:
        base[-1] = duration_s
    extra = [x for x in (boundaries or []) if 0 <= x <= duration_s]
    return np.unique(np.round(np.concatenate((base, extra)), 12))


def _make_slew_profile(m: SlewManeuver, start: float, end: float):
    duration = m.duration_s if m.timing_mode == TimingMode.DURATION else None
    if m.profile == ProfileKind.LINEAR:
        return LinearProfile(start, end, m.duration_s)
    if m.profile == ProfileKind.QUINTIC:
        return (
            QuinticProfile(start, end, m.duration_s)
            if duration is not None
            else QuinticProfile.constraints_driven(start, end, m.max_rate_deg_s, m.max_accel_deg_s2)
        )
    if m.profile == ProfileKind.S_CURVE:
        return SCurveProfile(
            start, end, m.max_rate_deg_s, m.max_accel_deg_s2, m.max_jerk_deg_s3, duration
        )
    if m.profile == ProfileKind.BANG_BANG:
        profile = BangBangProfile(start, end, m.max_accel_deg_s2)
        if duration is not None and duration < profile.duration_s - 1e-10:
            raise ValueError("Bang-Bang duration is shorter than its acceleration-limited minimum")
        return profile
    return BangCoastBangProfile(start, end, m.max_rate_deg_s, m.max_accel_deg_s2, duration)


def _scaled_evaluate(profile, local: np.ndarray, duration: float) -> MotionSample:
    natural = profile.duration_s
    if duration <= 0 or natural <= 0:
        raise ValueError("Maneuver duration must be positive")
    scale = natural / duration
    s = profile.evaluate(local * scale)
    return MotionSample(
        s.angle_deg,
        s.rate_deg_s * scale,
        s.accel_deg_s2 * scale**2,
        s.jerk_deg_s3 * scale**3,
        tuple(x / scale for x in s.discontinuities_s),
    )


def scan_computed_period(m: ScanManeuver) -> tuple[float, float]:
    """Compute (leg_duration_s, period_s) for a scan maneuver based on its profile and definition mode."""
    span = abs(m.max_angle_deg - m.min_angle_deg)
    d_dwell = max(0.0, m.dwell_at_min_s) + max(0.0, m.dwell_at_max_s)
    def_mode = getattr(m, "define_by", DefineBy.PERIOD)
    timing = getattr(m, "timing_mode", TimingMode.DURATION)

    if def_mode == DefineBy.RATE:
        rate = max(m.max_rate_deg_s, 1e-9)
        if m.profile in (ProfileKind.TRIANGLE, ProfileKind.LINEAR):
            leg_dur = span / rate
        elif m.profile == ProfileKind.SINUSOIDAL:
            leg_dur = span * np.pi / (2 * rate)
        elif m.profile == ProfileKind.QUINTIC:
            leg_dur = 1.875 * span / rate
        elif m.profile == ProfileKind.BCB:
            acc = max(m.max_accel_deg_s2, 1e-9)
            leg_dur = BangCoastBangProfile(0, span, rate, acc).duration_s
        elif m.profile == ProfileKind.S_CURVE:
            acc = max(m.max_accel_deg_s2, 1e-9)
            jerk = max(m.max_jerk_deg_s3, 1e-9)
            leg_dur = SCurveProfile(0, span, rate, acc, jerk).duration_s
        elif m.profile == ProfileKind.BANG_BANG:
            acc = max(m.max_accel_deg_s2, 1e-9)
            leg_dur = BangBangProfile(0, span, acc).duration_s
        else:
            leg_dur = span / rate
        period = 2 * leg_dur + d_dwell
        return float(leg_dur), float(period)

    if def_mode == DefineBy.CONSTRAINTS or timing == TimingMode.CONSTRAINT:
        acc = max(m.max_accel_deg_s2, 1e-9)
        jerk = max(m.max_jerk_deg_s3, 1e-9)
        rate = max(m.max_rate_deg_s, 1e-9)
        if m.profile in (ProfileKind.TRIANGLE, ProfileKind.LINEAR):
            leg_dur = span / rate
        elif m.profile == ProfileKind.SINUSOIDAL:
            leg_dur = HalfCosineProfile.constraints_driven(0, span, rate, acc, jerk).duration_s
        elif m.profile == ProfileKind.QUINTIC:
            leg_dur = QuinticProfile.constraints_driven(0, span, rate, acc).duration_s
        elif m.profile == ProfileKind.BCB:
            leg_dur = BangCoastBangProfile(0, span, rate, acc).duration_s
        elif m.profile == ProfileKind.BANG_BANG:
            leg_dur = BangBangProfile(0, span, acc).duration_s
        elif m.profile == ProfileKind.S_CURVE:
            leg_dur = SCurveProfile(0, span, rate, acc, jerk).duration_s
        else:
            leg_dur = span / rate
        period = 2 * leg_dur + d_dwell
        return float(leg_dur), float(period)

    # Otherwise PERIOD / Duration-driven:
    period = max(m.period_s, 1e-9)
    movement = max(period - d_dwell, 1e-9)
    leg_dur = movement / 2
    return float(leg_dur), float(period)


def maneuver_active_duration(m: Maneuver, scenario_duration: float) -> float:
    if isinstance(m, ScanManeuver):
        repeat_mode = getattr(m, "repeat_mode", RepeatMode.ENTIRE_SIMULATION)
        if repeat_mode == RepeatMode.ENTIRE_SIMULATION:
            return max(0.0, scenario_duration - m.start_time_s)
        if repeat_mode == RepeatMode.CYCLES and m.cycles > 0:
            _, period = scan_computed_period(m)
            return m.cycles * period
        return m.duration_s
    return getattr(m, "duration_s", 0.0)


def _scan_leg_profile(
    m: ScanManeuver,
    start: float,
    end: float,
    duration: typing.Optional[float] = None,
):
    d = abs(end - start)
    if d == 0:
        return LinearProfile(start, end, max(duration or 1e-6, 1e-6))
    if m.profile == ProfileKind.TRIANGLE or m.profile == ProfileKind.LINEAR:
        rate = max(m.max_rate_deg_s, 1e-9)
        leg_dur = duration if duration is not None else d / rate
        return LinearProfile(start, end, max(leg_dur, 1e-9))
    if m.profile == ProfileKind.SINUSOIDAL:
        if duration is not None:
            return HalfCosineProfile(start, end, duration)
        return HalfCosineProfile.constraints_driven(
            start, end, m.max_rate_deg_s, m.max_accel_deg_s2, m.max_jerk_deg_s3
        )
    if m.profile == ProfileKind.QUINTIC:
        if duration is not None:
            return QuinticProfile(start, end, duration)
        return QuinticProfile.constraints_driven(start, end, m.max_rate_deg_s, m.max_accel_deg_s2)
    if m.profile == ProfileKind.S_CURVE:
        return SCurveProfile(
            start, end, m.max_rate_deg_s, m.max_accel_deg_s2, m.max_jerk_deg_s3, duration
        )
    if m.profile == ProfileKind.BANG_BANG:
        profile = BangBangProfile(start, end, m.max_accel_deg_s2)
        if duration is not None and duration < profile.duration_s - 1e-10:
            raise ValueError("Scan period is shorter than the acceleration-limited minimum")
        return profile
    return BangCoastBangProfile(start, end, m.max_rate_deg_s, m.max_accel_deg_s2, duration)


def _scan_sample(
    m: ScanManeuver,
    local: np.ndarray,
    scenario_duration: float = 120.0,
    *,
    preserve_endpoint_derivatives: bool = False,
) -> tuple[MotionSample, float, list[float], float, list[tuple[float, float, str]]]:
    if m.max_angle_deg <= m.min_angle_deg:
        raise ValueError(f"{m.name}: scan maximum must exceed minimum")

    init_pos = getattr(m, "initial_position", InitialPosition.MINIMUM)
    if init_pos == InitialPosition.MINIMUM:
        start_deg = m.min_angle_deg
    elif init_pos == InitialPosition.CENTER:
        start_deg = (m.min_angle_deg + m.max_angle_deg) / 2.0
    elif init_pos == InitialPosition.MAXIMUM:
        start_deg = m.max_angle_deg
    elif init_pos == InitialPosition.CUSTOM:
        if not m.min_angle_deg <= m.custom_start_deg <= m.max_angle_deg:
            raise ValueError(f"{m.name}: custom start must lie inside the scan range")
        start_deg = m.custom_start_deg
    else:
        start_deg = m.min_angle_deg

    direction = 1 if m.initial_direction >= 0 else -1
    leg_duration, period = scan_computed_period(m)

    repeat_mode = getattr(m, "repeat_mode", RepeatMode.ENTIRE_SIMULATION)
    if repeat_mode == RepeatMode.ENTIRE_SIMULATION:
        duration = max(0.0, scenario_duration - m.start_time_s)
    elif repeat_mode == RepeatMode.DURATION:
        duration = max(m.duration_s, 1e-9)
    else:  # CYCLES
        cycles = m.cycles if m.cycles > 0 else 1.0
        duration = max(cycles * period, 1e-9)

    # Pure continuous sinusoidal motion without dwells
    if m.profile == ProfileKind.SINUSOIDAL and m.dwell_at_min_s == 0 and m.dwell_at_max_s == 0:
        center = (m.min_angle_deg + m.max_angle_deg) / 2.0
        amp = (m.max_angle_deg - m.min_angle_deg) / 2.0
        w = 2 * np.pi / period
        u = float(np.clip((start_deg - center) / max(amp, 1e-12), -1.0, 1.0))
        alpha = float(np.arcsin(u))
        phase_0 = alpha if direction >= 0 else (np.pi - alpha)

        if repeat_mode == RepeatMode.CYCLES and m.cycles > 0:
            duration = m.cycles * period

        t_eval = np.clip(local, 0.0, duration)
        x = w * t_eval + phase_0
        angle = center + amp * np.sin(x)
        rate = amp * w * np.cos(x)
        accel = -amp * w * w * np.sin(x)
        jerk = -amp * w**3 * np.cos(x)

        after = local > duration
        angle[after] = center + amp * np.sin(w * duration + phase_0)
        rate[after] = 0.0
        accel[after] = 0.0
        jerk[after] = 0.0

        first_k = int(np.floor((phase_0 - np.pi / 2) / np.pi)) - 1
        reversals: list[float] = []
        for k in range(first_k, first_k + int(np.ceil(duration * w / np.pi)) + 5):
            t_rev = (np.pi / 2 + k * np.pi - phase_0) / w
            if 1e-9 < t_rev <= duration + 1e-11:
                reversals.append(float(t_rev))
        return (
            MotionSample(angle, rate, accel, jerk, tuple(reversals)),
            duration,
            reversals,
            period,
            [],
        )

    # Multi-leg piecewise trajectory for all general cases
    class Piece:
        __slots__ = ("dur", "end_val", "kind", "profile_obj", "start_val", "t0")

        def __init__(self, kind, t0, dur, start_val, end_val, profile_obj=None):
            self.kind = kind
            self.t0 = t0
            self.dur = dur
            self.start_val = start_val
            self.end_val = end_val
            self.profile_obj = profile_obj

    pieces: list[Piece] = []
    reversals = []
    dwell_events: list[tuple[float, float, str]] = []
    t_cur = 0.0
    cur_pos = start_deg
    cur_dir = direction
    span = m.max_angle_deg - m.min_angle_deg

    # Initial leg if not starting at the turnaround boundary
    if cur_dir > 0:
        if cur_pos < m.max_angle_deg - 1e-9:
            part_frac = (m.max_angle_deg - cur_pos) / span
            part_dur = (
                leg_duration * part_frac
                if m.define_by == DefineBy.PERIOD
                or (
                    m.define_by == DefineBy.RATE
                    and (part_frac == 1 or m.profile in (ProfileKind.TRIANGLE, ProfileKind.LINEAR))
                )
                else None
            )
            p = _scan_leg_profile(m, cur_pos, m.max_angle_deg, part_dur)
            actual_dur = part_dur if part_dur is not None else p.duration_s
            pieces.append(Piece("leg", t_cur, actual_dur, cur_pos, m.max_angle_deg, p))
            t_cur += actual_dur
            reversals.append(t_cur)
            cur_pos = m.max_angle_deg
            cur_dir = -1
            if m.dwell_at_max_s > 0:
                pieces.append(Piece("dwell", t_cur, m.dwell_at_max_s, cur_pos, cur_pos))
                dwell_events.append((t_cur, t_cur + m.dwell_at_max_s, "maximum"))
                t_cur += m.dwell_at_max_s
        else:
            cur_dir = -1
            if m.dwell_at_max_s > 0:
                pieces.append(Piece("dwell", t_cur, m.dwell_at_max_s, cur_pos, cur_pos))
                dwell_events.append((t_cur, t_cur + m.dwell_at_max_s, "maximum"))
                t_cur += m.dwell_at_max_s
    else:  # cur_dir < 0
        if cur_pos > m.min_angle_deg + 1e-9:
            part_frac = (cur_pos - m.min_angle_deg) / span
            part_dur = (
                leg_duration * part_frac
                if m.define_by == DefineBy.PERIOD
                or (
                    m.define_by == DefineBy.RATE
                    and (part_frac == 1 or m.profile in (ProfileKind.TRIANGLE, ProfileKind.LINEAR))
                )
                else None
            )
            p = _scan_leg_profile(m, cur_pos, m.min_angle_deg, part_dur)
            actual_dur = part_dur if part_dur is not None else p.duration_s
            pieces.append(Piece("leg", t_cur, actual_dur, cur_pos, m.min_angle_deg, p))
            t_cur += actual_dur
            reversals.append(t_cur)
            cur_pos = m.min_angle_deg
            cur_dir = 1
            if m.dwell_at_min_s > 0:
                pieces.append(Piece("dwell", t_cur, m.dwell_at_min_s, cur_pos, cur_pos))
                dwell_events.append((t_cur, t_cur + m.dwell_at_min_s, "minimum"))
                t_cur += m.dwell_at_min_s
        else:
            cur_dir = 1
            if m.dwell_at_min_s > 0:
                pieces.append(Piece("dwell", t_cur, m.dwell_at_min_s, cur_pos, cur_pos))
                dwell_events.append((t_cur, t_cur + m.dwell_at_min_s, "minimum"))
                t_cur += m.dwell_at_min_s

    # Generate steady cycles
    p_up = _scan_leg_profile(m, m.min_angle_deg, m.max_angle_deg, leg_duration)
    p_down = _scan_leg_profile(m, m.max_angle_deg, m.min_angle_deg, leg_duration)

    max_safety_iterations = 20000
    iter_count = 0
    while t_cur < duration and iter_count < max_safety_iterations:
        iter_count += 1
        if cur_dir > 0:
            pieces.append(Piece("leg", t_cur, leg_duration, m.min_angle_deg, m.max_angle_deg, p_up))
            t_cur += leg_duration
            reversals.append(t_cur)
            cur_pos = m.max_angle_deg
            cur_dir = -1
            if m.dwell_at_max_s > 0:
                pieces.append(Piece("dwell", t_cur, m.dwell_at_max_s, cur_pos, cur_pos))
                dwell_events.append((t_cur, t_cur + m.dwell_at_max_s, "maximum"))
                t_cur += m.dwell_at_max_s
        else:
            pieces.append(
                Piece("leg", t_cur, leg_duration, m.max_angle_deg, m.min_angle_deg, p_down)
            )
            t_cur += leg_duration
            reversals.append(t_cur)
            cur_pos = m.min_angle_deg
            cur_dir = 1
            if m.dwell_at_min_s > 0:
                pieces.append(Piece("dwell", t_cur, m.dwell_at_min_s, cur_pos, cur_pos))
                dwell_events.append((t_cur, t_cur + m.dwell_at_min_s, "minimum"))
                t_cur += m.dwell_at_min_s

    if t_cur < duration:
        raise ValueError("Scan exceeds supported number of legs; reduce duration or cycle count")

    reversals = [r for r in reversals if 1e-9 < r <= duration + 1e-11]

    angle = np.full_like(local, cur_pos)
    rate = np.zeros_like(local)
    accel = np.zeros_like(local)
    jerk = np.zeros_like(local)

    for piece in pieces:
        p_start = piece.t0
        p_end = min(p_start + piece.dur, duration)
        if p_start >= duration:
            continue
        mask = (local >= p_start) & (local < p_end)
        if not np.any(mask):
            continue
        if piece.kind == "dwell":
            angle[mask] = piece.start_val
            rate[mask] = 0.0
            accel[mask] = 0.0
            jerk[mask] = 0.0
        else:
            tau = local[mask] - p_start
            s = _scaled_evaluate(piece.profile_obj, tau, piece.dur)
            angle[mask] = s.angle_deg
            rate[mask] = s.rate_deg_s
            accel[mask] = s.accel_deg_s2
            jerk[mask] = s.jerk_deg_s3

    after = local >= duration - 1e-12
    if np.any(after):
        last_angle = start_deg
        last_rate = last_accel = last_jerk = 0.0
        for piece in pieces:
            if piece.t0 <= duration <= piece.t0 + piece.dur + 1e-12:
                if piece.kind == "dwell":
                    last_angle = piece.start_val
                else:
                    s_end = _scaled_evaluate(
                        piece.profile_obj,
                        np.array([min(piece.dur, duration - piece.t0)]),
                        piece.dur,
                    )
                    last_angle = float(s_end.angle_deg[0])
                    last_rate = float(s_end.rate_deg_s[0])
                    last_accel = float(s_end.accel_deg_s2[0])
                    last_jerk = float(s_end.jerk_deg_s3[0])
                break
            elif piece.t0 + piece.dur < duration:
                last_angle = piece.end_val
        angle[after] = last_angle
        rate[after] = 0.0
        accel[after] = 0.0
        jerk[after] = 0.0
        if preserve_endpoint_derivatives:
            at_end = np.isclose(local, duration, rtol=0, atol=1e-12)
            rate[at_end], accel[at_end], jerk[at_end] = last_rate, last_accel, last_jerk

    return (
        MotionSample(angle, rate, accel, jerk, tuple(reversals)),
        duration,
        reversals,
        period,
        dwell_events,
    )


def _read_custom(m: CustomManeuver) -> dict[str, np.ndarray]:
    path = Path(m.csv_path)
    if not path.is_file():
        raise ValueError(f"{m.name}: custom CSV does not exist: {path}")
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or "time_s" not in rows[0]:
        raise ValueError(f"{m.name}: CSV must contain time_s")
    try:
        result = {
            key: np.array([float(row[key]) for row in rows], float)
            for key in rows[0]
            if key and all(row.get(key) not in ("", None) for row in rows)
        }
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{m.name}: CSV time and angle cells must be numbers") from exc
    if "time_s" not in result:
        raise ValueError(f"{m.name}: every CSV row must contain a numeric time_s")
    if len(result["time_s"]) < 2 or np.any(np.diff(result["time_s"]) <= 0):
        raise ValueError(f"{m.name}: CSV time_s must be strictly increasing")
    if any(not np.isfinite(values).all() for values in result.values()):
        raise ValueError(f"{m.name}: CSV contains NaN or infinity")
    if result["time_s"][0] != 0:
        raise ValueError(f"{m.name}: CSV local time must begin at 0 s")
    if not m.axes or any(axis.lower() + "_deg" not in result for axis in m.axes):
        raise ValueError(f"{m.name}: CSV must supply every selected axis")
    return result


def generate_solution(
    project: Project, _extra_boundaries: typing.Optional[list[float]] = None
) -> AttitudeSolution:
    """Compute the sole attitude solution used by the viewer, plots and exporters."""
    project.config.validate()
    enabled = [m for m in project.maneuvers if m.enabled]
    boundaries = [
        x
        for m in enabled
        for x in (
            m.start_time_s,
            m.start_time_s + maneuver_active_duration(m, project.config.duration_s),
        )
    ]
    boundaries.extend(_extra_boundaries or [])
    time = build_time_array(project.config.duration_s, project.config.calculation_dt_s, boundaries)
    n = len(time)
    ypr = np.zeros((n, 3))
    rates = np.zeros((n, 3))
    accels = np.zeros((n, 3))
    intervals: list[AxisInterval] = []
    events: list[EngineeringEvent] = []
    violations: list[EngineeringEvent] = []
    resolved: list[ResolvedSegment] = []

    sequential = project.program_mode == ProgramMode.SEQUENTIAL

    # In the legacy contract Holds are baseline commands and intentionally never
    # conflict with axis maneuvers.  Sequential programs handle them as owned
    # intervals in the ordered command loop below.
    for m in (x for x in enabled if isinstance(x, HoldManeuver) and not sequential):
        if m.duration_s <= 0:
            raise ValueError(f"{m.name}: duration must be positive")
        if m.start_time_s < 0 or m.start_time_s > project.config.duration_s:
            raise ValueError(f"{m.name}: start time is outside the project timeline")
        mask = (time >= m.start_time_s) & (time <= m.start_time_s + m.duration_s)
        ypr[mask] = (m.roll_deg, m.pitch_deg, m.yaw_deg)
        events.extend(
            (
                EngineeringEvent(
                    EventType.MANEUVER_START,
                    m.start_time_s,
                    f"Start {m.name}",
                    maneuver=m.name,
                ),
                EngineeringEvent(
                    EventType.MANEUVER_END,
                    m.start_time_s + m.duration_s,
                    f"End {m.name}",
                    maneuver=m.name,
                ),
            )
        )

    commands = sorted(
        (x for x in enabled if sequential or not isinstance(x, HoldManeuver)),
        key=lambda x: x.start_time_s,
    )
    for m in commands:
        start = m.start_time_s
        if start < 0 or start > project.config.duration_s:
            raise ValueError(f"{m.name}: start time is outside the project timeline")
        events.append(
            EngineeringEvent(EventType.MANEUVER_START, start, f"Start {m.name}", maneuver=m.name)
        )
        if isinstance(m, HoldManeuver):
            if m.duration_s <= 0:
                raise ValueError(f"{m.name}: duration must be positive")
            end = start + m.duration_s
            owned_axes = [axis for axis in m.axes if axis in AXIS_INDEX]
            if not owned_axes:
                raise ValueError(f"{m.name}: Hold must own at least one axis")
            start_index = int(np.searchsorted(time, start, side="left"))
            incoming = ypr[start_index].copy()
            incoming_rate = rates[start_index].copy()
            explicit = np.array((m.roll_deg, m.pitch_deg, m.yaw_deg), dtype=float)
            for axis in owned_axes:
                idx = AXIS_INDEX[axis]
                target = (
                    incoming[idx]
                    if m.attitude_source == HoldAttitudeSource.INCOMING
                    else explicit[idx]
                )
                if start > 1e-10 and abs(incoming_rate[idx]) > 1e-6:
                    violations.append(
                        EngineeringEvent(
                            EventType.CONSTRAINT_VIOLATION,
                            start,
                            f"{m.name}: Hold starts while {axis} rate is {incoming_rate[idx]:.6g} deg/s; insert a stopping transition or move it to a zero-rate boundary",
                            Severity.ERROR,
                            m.name,
                            axis,
                            float(incoming_rate[idx]),
                            0.0,
                        )
                    )
                if (
                    m.attitude_source == HoldAttitudeSource.EXPLICIT
                    and start > 1e-10
                    and abs(target - incoming[idx]) > 1e-6
                ):
                    violations.append(
                        EngineeringEvent(
                            EventType.CONSTRAINT_VIOLATION,
                            start,
                            f"{m.name}: explicit {axis} target would jump by {target - incoming[idx]:.6g} deg",
                            Severity.ERROR,
                            m.name,
                            axis,
                            float(target - incoming[idx]),
                            0.0,
                        )
                    )
                mask = (time >= start) & (time <= end)
                ypr[mask, idx] = target
                rates[mask, idx] = 0.0
                accels[mask, idx] = 0.0
                ypr[time > end, idx] = target
                rates[time > end, idx] = 0.0
                accels[time > end, idx] = 0.0
                intervals.append(AxisInterval(axis, start, end, m.name))
                resolved.append(ResolvedSegment(m.id, axis, start, end, 0, 0, 0, 0))
        elif isinstance(m, ScanManeuver):
            # Evaluate once using all local values; active duration may be constraint-derived.
            preliminary_local = np.maximum(time - start, 0)
            sample, duration, reversals, _period, dwell_events = _scan_sample(
                m,
                preliminary_local,
                project.config.duration_s,
                preserve_endpoint_derivatives=True,
            )
            end = start + duration
            boundary_sample = _scan_sample(
                m,
                np.array([0.0, duration]),
                project.config.duration_s,
                preserve_endpoint_derivatives=True,
            )[0]
            resolved.append(
                ResolvedSegment(
                    m.id,
                    m.axis.value,
                    start,
                    end,
                    *[float(x) for x in boundary_sample.rate_deg_s],
                    *[float(x) for x in boundary_sample.accel_deg_s2],
                )
            )
            mask = (time >= start) & (time <= end)
            idx = AXIS_INDEX[m.axis.value]
            if start > 1e-10:
                start_index = int(np.searchsorted(time, start, side="left"))
                jump = float(sample.angle_deg[start_index] - ypr[start_index, idx])
                if abs(jump) > 1e-6:
                    violations.append(
                        EngineeringEvent(
                            EventType.CONSTRAINT_VIOLATION,
                            start,
                            f"{m.name}: scan starts with a hidden {jump:.6g} deg jump on {m.axis.value}; match Initial Position or add a Slew",
                            Severity.ERROR,
                            m.name,
                            m.axis.value,
                            jump,
                            0.0,
                        )
                    )
            ypr[mask, idx] = sample.angle_deg[mask]
            rates[mask, idx] = sample.rate_deg_s[mask]
            accels[mask, idx] = sample.accel_deg_s2[mask]
            final = _scan_sample(m, np.array([duration]), project.config.duration_s)[0]
            ypr[time > end, idx] = final.angle_deg[0]
            rates[time > end, idx] = 0
            accels[time > end, idx] = 0
            intervals.append(AxisInterval(m.axis.value, start, end, m.name))
            for relative in reversals:
                if start + relative <= project.config.duration_s:
                    ideal = m.profile in (ProfileKind.TRIANGLE, ProfileKind.LINEAR)
                    events.append(
                        EngineeringEvent(
                            EventType.IDEAL_DISCONTINUITY if ideal else EventType.SCAN_REVERSAL,
                            start + relative,
                            "Ideal velocity discontinuity" if ideal else "Scan reversal",
                            Severity.WARNING if ideal else Severity.INFO,
                            m.name,
                        )
                    )
            for d_start, d_end, bound in dwell_events:
                if start + d_start <= project.config.duration_s:
                    events.append(
                        EngineeringEvent(
                            EventType.DWELL_START,
                            start + d_start,
                            f"Dwell at {bound} starts",
                            maneuver=m.name,
                        )
                    )
                if start + d_end <= project.config.duration_s:
                    events.append(
                        EngineeringEvent(
                            EventType.DWELL_END,
                            min(start + d_end, start + duration),
                            f"Dwell at {bound} ends",
                            maneuver=m.name,
                        )
                    )
        elif isinstance(m, SlewManeuver):
            profiles = {}
            durations = []
            targets = [m.target_roll_deg, m.target_pitch_deg, m.target_yaw_deg]
            for axis in m.axes:
                idx = AXIS_INDEX[axis]
                before = np.where(time <= start + 1e-12)[0][-1]
                profile = _make_slew_profile(m, float(ypr[before, idx]), targets[idx])
                profiles[axis] = profile
                durations.append(
                    m.duration_s if m.timing_mode == TimingMode.DURATION else profile.duration_s
                )
            common = max(durations, default=m.duration_s) if m.synchronized_axes else None
            end = start + (common or max(durations, default=m.duration_s))
            mask = (time >= start) & (time <= end)
            local = time[mask] - start
            for axis, profile in profiles.items():
                idx = AXIS_INDEX[axis]
                axis_duration = common or (
                    m.duration_s if m.timing_mode == TimingMode.DURATION else profile.duration_s
                )
                axis_mask = local <= axis_duration + 1e-12
                sample = _scaled_evaluate(profile, local[axis_mask], axis_duration)
                indices = np.flatnonzero(mask)[axis_mask]
                ypr[indices, idx] = sample.angle_deg
                rates[indices, idx] = sample.rate_deg_s
                accels[indices, idx] = sample.accel_deg_s2
                ypr[time > start + axis_duration, idx] = targets[idx]
                rates[time > start + axis_duration, idx] = 0
                accels[time > start + axis_duration, idx] = 0
                intervals.append(AxisInterval(axis, start, start + axis_duration, m.name))
                boundary_sample = _scaled_evaluate(
                    profile, np.array([0.0, axis_duration]), axis_duration
                )
                resolved.append(
                    ResolvedSegment(
                        m.id,
                        axis,
                        start,
                        start + axis_duration,
                        *[float(x) for x in boundary_sample.rate_deg_s],
                        *[float(x) for x in boundary_sample.accel_deg_s2],
                    )
                )
        elif isinstance(m, CustomManeuver):
            data = _read_custom(m)
            duration = min(m.duration_s, float(data["time_s"][-1]))
            end = start + duration
            mask = (time >= start) & (time <= end)
            local = time[mask] - start
            for axis, column in (("Roll", "roll_deg"), ("Pitch", "pitch_deg"), ("Yaw", "yaw_deg")):
                if axis in m.axes and column in data:
                    idx = AXIS_INDEX[axis]
                    if start > 1e-10:
                        start_index = int(np.searchsorted(time, start, side="left"))
                        jump = float(data[column][0] - ypr[start_index, idx])
                        if abs(jump) > 1e-6:
                            violations.append(
                                EngineeringEvent(
                                    EventType.CONSTRAINT_VIOLATION,
                                    start,
                                    f"{m.name}: imported {axis} starts with a hidden {jump:.6g} deg jump",
                                    Severity.ERROR,
                                    m.name,
                                    axis,
                                    jump,
                                    0.0,
                                )
                            )
                    ypr[mask, idx] = np.interp(local, data["time_s"], data[column])
                    if len(local) >= 2:
                        rates[mask, idx] = np.gradient(ypr[mask, idx], local, edge_order=1)
                        accels[mask, idx] = np.gradient(rates[mask, idx], local, edge_order=1)
                    ypr[time > end, idx] = np.interp(duration, data["time_s"], data[column])
                    rates[time > end, idx] = 0
                    accels[time > end, idx] = 0
                    intervals.append(AxisInterval(axis, start, end, m.name))
                    slopes = np.diff(data[column]) / np.diff(data["time_s"])
                    last = min(
                        len(slopes) - 1, max(0, np.searchsorted(data["time_s"], duration) - 1)
                    )
                    resolved.append(
                        ResolvedSegment(
                            m.id,
                            axis,
                            start,
                            end,
                            float(slopes[0]),
                            float(slopes[last]),
                            0,
                            0,
                        )
                    )
        else:
            raise TypeError(f"Unsupported maneuver {type(m).__name__}")
        events.append(
            EngineeringEvent(EventType.MANEUVER_END, end, f"End {m.name}", maneuver=m.name)
        )

    actual_ends = [interval.end_s for interval in intervals]
    event_boundaries = [event.time_s for event in events]
    missing = [
        value
        for value in (*actual_ends, *event_boundaries)
        if 0 <= value <= project.config.duration_s
        and not np.any(np.isclose(time, value, atol=1e-11, rtol=0))
    ]
    if missing:
        combined = list(_extra_boundaries or [])
        new_boundaries = [
            value
            for value in missing
            if not np.any(np.isclose(combined, value, atol=1e-11, rtol=0))
        ]
        if new_boundaries:
            return generate_solution(project, combined + new_boundaries)

    for first, second in find_overlaps(intervals):
        violations.append(
            EngineeringEvent(
                EventType.CONSTRAINT_VIOLATION,
                second.start_s,
                f"Same-axis overlap on {first.axis}: {first.name} and {second.name}",
                Severity.ERROR,
                second.name,
                first.axis,
            )
        )

    if sequential:
        # Compare actual profile derivatives before any implicit hold/clamping.
        # A gap is an implicit hold; the final scenario cut is not a commanded stop.
        for axis in AXIS_INDEX:
            track = sorted((r for r in resolved if r.axis == axis), key=lambda r: r.start_s)
            joins = []
            for i, segment in enumerate(track):
                previous = track[i - 1] if i else None
                adjacent = previous is not None and abs(previous.end_s - segment.start_s) < 1e-9
                if segment.start_s > 0:
                    joins.append(
                        (
                            segment.start_s,
                            segment.maneuver_id,
                            segment.entry_rate - (previous.exit_rate if adjacent else 0),
                            segment.entry_accel - (previous.exit_accel if adjacent else 0),
                        )
                    )
                following = track[i + 1] if i + 1 < len(track) else None
                if segment.end_s < project.config.duration_s - 1e-9 and (
                    following is None or following.start_s > segment.end_s + 1e-9
                ):
                    joins.append(
                        (
                            segment.end_s,
                            segment.maneuver_id,
                            -segment.exit_rate,
                            -segment.exit_accel,
                        )
                    )
            for instant, identity, delta_rate, delta_accel in joins:
                name = next(m.name for m in enabled if m.id == identity)
                if abs(delta_rate) > 1e-6:
                    violations.append(
                        EngineeringEvent(
                            EventType.CONSTRAINT_VIOLATION,
                            instant,
                            f"{name}: {axis} velocity discontinuity {delta_rate:.6g} deg/s; add a stopping transition or use a zero-rate boundary",
                            Severity.ERROR,
                            name,
                            axis,
                            delta_rate,
                            0.0,
                        )
                    )
                elif abs(delta_accel) > 1e-6:
                    events.append(
                        EngineeringEvent(
                            EventType.IDEAL_DISCONTINUITY,
                            instant,
                            f"{name}: {axis} acceleration step {delta_accel:.6g} deg/s² implies unbounded ideal jerk",
                            Severity.WARNING,
                            name,
                            axis,
                            delta_accel,
                            0.0,
                        )
                    )

    rotations = ypr321_to_body_to_reference(ypr[:, 0], ypr[:, 1], ypr[:, 2])
    # STK stores reference-to-body, scalar-last quaternions.
    quaternions = unwrap_quaternion_signs(rotations.inv().as_quat())
    body_rate, body_accel, body_jerk = body_kinematics(rotations, time)
    violations.extend(
        validate_constraints(
            time, ypr[:, 0], ypr[:, 1], ypr[:, 2], body_rate, body_accel, body_jerk, project.limits
        )
    )
    warnings = tuple(e.message for e in (*events, *violations) if e.severity == Severity.WARNING)
    result = AttitudeSolution(
        time,
        ypr[:, 0],
        ypr[:, 1],
        ypr[:, 2],
        quaternions,
        rates,
        accels,
        body_rate,
        body_accel,
        body_jerk,
        tuple(sorted(events, key=lambda e: e.time_s)),
        warnings,
        tuple(violations),
        tuple(resolved),
    )
    result.validate_arrays()
    return result
