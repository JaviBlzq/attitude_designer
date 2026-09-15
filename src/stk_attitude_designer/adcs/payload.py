"""Settling, payload-usability, and exposure-window calculations."""

from __future__ import annotations

from dataclasses import dataclass
import typing

import numpy as np
from numpy.typing import NDArray

from .._compat import compat_zip as zip
from ..domain.solution import AttitudeSolution, EventType
from ..engine.rotations import ypr321_to_body_to_reference
from .config import PayloadConfig, SettlingConfig, SettlingMode


@dataclass(frozen=True)
class PayloadAnalysis:
    stable: NDArray[np.bool_]
    usable: NDArray[np.bool_]
    exposure_start_valid: NDArray[np.bool_]
    off_nadir_deg: NDArray[np.float64]
    usable_intervals: tuple[tuple[float, float], ...]
    exposure_intervals: tuple[tuple[float, float], ...]


def _held_true(
    time: NDArray[np.float64], valid: NDArray[np.bool_], window_s: float
) -> NDArray[np.bool_]:
    if window_s <= 0:
        return valid.copy()
    result = np.zeros(len(time), dtype=bool)
    start = 0
    for i, is_valid in enumerate(valid):
        if not is_valid:
            start = i + 1
        elif time[i] - time[start] >= window_s - 1e-12:
            result[i] = True
    return result


def settling_timeline(solution: AttitudeSolution, config: SettlingConfig) -> NDArray[np.bool_]:
    time = solution.time_s
    if config.mode == SettlingMode.FIXED:
        stable = np.ones(len(time), dtype=bool)
        triggers = [
            event.time_s
            for event in solution.events
            if event.type in (EventType.MANEUVER_END, EventType.SCAN_REVERSAL)
        ]
        for trigger in triggers:
            stable[(time >= trigger) & (time < trigger + config.fixed_time_s)] = False
        return stable
    instantaneous = (
        np.linalg.norm(solution.body_rate_deg_s, axis=1) <= config.rate_threshold_deg_s
    ) & (np.linalg.norm(solution.body_accel_deg_s2, axis=1) <= config.accel_threshold_deg_s2)
    return _held_true(time, instantaneous, config.stable_window_s)


def boolean_intervals(
    time_s: NDArray[np.float64], mask: NDArray[np.bool_], minimum_duration_s: float = 0.0
) -> tuple[tuple[float, float], ...]:
    padded = np.r_[False, mask, False]
    transitions = np.diff(padded.astype(np.int8))
    starts = np.flatnonzero(transitions == 1)
    stops = np.flatnonzero(transitions == -1) - 1
    return tuple(
        (float(time_s[a]), float(time_s[b]))
        for a, b in zip(starts, stops, strict=True)
        if time_s[b] - time_s[a] >= minimum_duration_s - 1e-12
    )


def _boresight(axis: str) -> NDArray[np.float64]:
    sign = -1.0 if axis.startswith("-") else 1.0
    vectors = {"X": [1, 0, 0], "Y": [0, 1, 0], "Z": [0, 0, 1]}
    return sign * np.asarray(vectors.get(axis[-1:].upper(), vectors["Z"]), dtype=float)


def off_nadir_timeline(
    solution: AttitudeSolution, boresight_axis: str = "+Z"
) -> NDArray[np.float64]:
    """Calculate payload off-nadir angle for an attitude timeline."""
    body_axis = _boresight(boresight_axis)
    rotations = ypr321_to_body_to_reference(solution.roll_deg, solution.pitch_deg, solution.yaw_deg)
    ref_vectors = rotations.apply(np.broadcast_to(body_axis, (len(solution.time_s), 3)))
    cosine = np.clip(ref_vectors @ body_axis, -1.0, 1.0)
    return np.rad2deg(np.arccos(cosine))


def analyze_payload(
    solution: AttitudeSolution,
    settling: SettlingConfig,
    payload: PayloadConfig,
    jitter_arcsec: NDArray[np.float64],
    boresight_axis: str = "+Z",
    prepared_off_nadir_deg: typing.Optional[NDArray[np.float64]] = None,
) -> PayloadAnalysis:
    time = solution.time_s
    stable = settling_timeline(solution, settling)
    off_nadir = (
        off_nadir_timeline(solution, boresight_axis)
        if prepared_off_nadir_deg is None
        else np.asarray(prepared_off_nadir_deg, dtype=float)
    )
    if off_nadir.shape != time.shape:
        raise ValueError("Prepared off-nadir timeline must match the attitude time shape")
    if not payload.enabled:
        usable = np.ones(len(time), dtype=bool)
    else:
        usable = (
            stable
            & (off_nadir <= payload.max_off_nadir_deg)
            & (np.linalg.norm(solution.body_rate_deg_s, axis=1) <= payload.max_body_rate_deg_s)
            & (np.linalg.norm(solution.body_accel_deg_s2, axis=1) <= payload.max_body_accel_deg_s2)
            & (jitter_arcsec <= payload.max_jitter_arcsec)
        )
    if payload.require_dwell:
        usable &= _held_true(time, usable, payload.minimum_stable_duration_s)
    intervals = boolean_intervals(time, usable, payload.minimum_stable_duration_s)
    exposure_valid = np.zeros(len(time), dtype=bool)
    exposure_condition = (
        usable
        & (
            np.linalg.norm(solution.body_rate_deg_s, axis=1)
            <= payload.max_rate_during_exposure_deg_s
        )
        & (
            np.linalg.norm(solution.body_accel_deg_s2, axis=1)
            <= payload.max_accel_during_exposure_deg_s2
        )
    )
    for start, end in boolean_intervals(time, exposure_condition):
        exposure_valid[(time >= start) & (time <= end - payload.exposure_time_s + 1e-12)] = True
    return PayloadAnalysis(
        stable,
        usable,
        exposure_valid,
        off_nadir,
        intervals,
        boolean_intervals(time, exposure_valid),
    )
