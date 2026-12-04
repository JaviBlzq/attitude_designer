"""ECSS-E-ST-60-30C inspired AOCS mode state machine with dwell times and FDIR."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class AOCSMode(str, Enum):
    """Standard ECSS-E-ST-60-30C spacecraft AOCS operating modes."""

    DETUMBLE = "DETUMBLE"
    SAFE_SUN_ACQ = "SAFE_SUN_ACQ"
    COARSE_NADIR = "COARSE_NADIR"
    FINE_NADIR = "FINE_NADIR"
    TARGET_TRACK = "TARGET_TRACK"
    MOMENTUM_UNLOAD = "MOMENTUM_UNLOAD"
    SAFE_FAULT = "SAFE_FAULT"


@dataclass(frozen=True)
class ModeThresholds:
    """Guard thresholds and dwell durations for AOCS mode transitions."""

    detumble_exit_rate_deg_s: float = 0.5
    detumble_reentry_rate_deg_s: float = 3.0
    detumble_dwell_s: float = 10.0

    sun_acq_exit_error_deg: float = 10.0
    sun_acq_exit_rate_deg_s: float = 0.5
    sun_acq_dwell_s: float = 10.0

    coarse_nadir_exit_error_deg: float = 5.0
    coarse_nadir_exit_rate_deg_s: float = 0.3
    coarse_nadir_dwell_s: float = 10.0

    fine_nadir_max_error_deg: float = 10.0
    target_track_max_error_deg: float = 15.0

    rw_saturation_enter_fraction: float = 0.80
    rw_saturation_exit_fraction: float = 0.30
    unload_dwell_s: float = 5.0

    low_soc_enter: float = 0.20
    low_soc_exit: float = 0.35

    high_rate_fault_deg_s: float = 12.0
    fault_recovery_dwell_s: float = 15.0


@dataclass(frozen=True)
class ModeSignals:
    """Telemetry snapshot evaluated by the mode machine at each cycle."""

    time_s: float
    body_rate_deg_s: float
    pointing_error_deg: float
    sun_error_deg: float = 0.0
    battery_soc: float = 1.0
    rw_saturation_fraction: float = 0.0
    star_tracker_valid: bool = True
    sun_visible: bool = True
    fault_active: bool = False
    commanded_mode: AOCSMode | None = None


@dataclass(frozen=True)
class ModeTransition:
    """Audit record of a mode transition."""

    time_s: float
    from_mode: AOCSMode
    to_mode: AOCSMode
    reason: str


class AOCSModeMachine:
    """Deterministic finite state machine for closed-loop AOCS mode management."""

    def __init__(
        self,
        initial_mode: AOCSMode | str = AOCSMode.DETUMBLE,
        thresholds: ModeThresholds | None = None,
    ) -> None:
        self.thresholds = thresholds or ModeThresholds()
        self.current_mode = (
            initial_mode if isinstance(initial_mode, AOCSMode) else AOCSMode(str(initial_mode))
        )
        self.mode_entry_time_s: float = 0.0
        self.previous_nominal_mode: AOCSMode = AOCSMode.FINE_NADIR
        self.transitions: list[ModeTransition] = []
        self._guard_since: dict[str, float | None] = {}

    def _check_dwell(self, key: str, condition: bool, time_s: float, dwell_s: float) -> bool:
        """Return True once ``condition`` has held continuously for ``dwell_s``."""
        if not condition:
            self._guard_since[key] = None
            return False
        start = self._guard_since.get(key)
        if start is None:
            self._guard_since[key] = time_s
            return dwell_s <= 0.0
        return (time_s - start) >= dwell_s

    def _transition(self, target: AOCSMode, time_s: float, reason: str) -> AOCSMode:
        if target == self.current_mode:
            return self.current_mode
        if self.current_mode in (
            AOCSMode.COARSE_NADIR,
            AOCSMode.FINE_NADIR,
            AOCSMode.TARGET_TRACK,
        ):
            self.previous_nominal_mode = self.current_mode
        self.transitions.append(
            ModeTransition(
                time_s=time_s,
                from_mode=self.current_mode,
                to_mode=target,
                reason=reason,
            )
        )
        self.current_mode = target
        self.mode_entry_time_s = time_s
        self._guard_since.clear()
        return self.current_mode

    def update(self, signals: ModeSignals) -> AOCSMode:
        """Evaluate guards and FDIR rules, returning the active ``AOCSMode``."""
        th = self.thresholds
        t = signals.time_s
        mode = self.current_mode

        # 1. Highest-priority FDIR fault guard
        if signals.fault_active:
            if mode != AOCSMode.SAFE_FAULT:
                return self._transition(AOCSMode.SAFE_FAULT, t, "FDIR fault active")
            self._guard_since["fault_clear"] = None
            return mode

        # 2. High-rate anomaly guard from nominal/unload modes
        if (
            mode
            in (
                AOCSMode.SAFE_SUN_ACQ,
                AOCSMode.COARSE_NADIR,
                AOCSMode.FINE_NADIR,
                AOCSMode.TARGET_TRACK,
                AOCSMode.MOMENTUM_UNLOAD,
            )
            and signals.body_rate_deg_s >= th.high_rate_fault_deg_s
        ):
            return self._transition(AOCSMode.SAFE_FAULT, t, "Excessive body rate FDIR")

        # 3. Low battery State-of-Charge safeguard from payload/nominal modes
        if (
            mode
            in (
                AOCSMode.COARSE_NADIR,
                AOCSMode.FINE_NADIR,
                AOCSMode.TARGET_TRACK,
                AOCSMode.MOMENTUM_UNLOAD,
            )
            and signals.battery_soc <= th.low_soc_enter
        ):
            return self._transition(AOCSMode.SAFE_SUN_ACQ, t, "Low battery SoC protection")

        # 4. Mode-specific transition guards
        if mode == AOCSMode.SAFE_FAULT:
            recovered = self._check_dwell(
                "fault_clear", not signals.fault_active, t, th.fault_recovery_dwell_s
            )
            if recovered:
                if signals.body_rate_deg_s > th.detumble_exit_rate_deg_s:
                    return self._transition(
                        AOCSMode.DETUMBLE, t, "FDIR cleared with residual rate -> DETUMBLE"
                    )
                return self._transition(
                    AOCSMode.SAFE_SUN_ACQ, t, "FDIR cleared -> SAFE_SUN_ACQ"
                )
            return mode

        if mode == AOCSMode.DETUMBLE:
            rate_ok = signals.body_rate_deg_s <= th.detumble_exit_rate_deg_s
            if self._check_dwell("detumble_exit", rate_ok, t, th.detumble_dwell_s):
                return self._transition(AOCSMode.SAFE_SUN_ACQ, t, "Body rate damped below threshold")
            return mode

        if mode == AOCSMode.SAFE_SUN_ACQ:
            if signals.body_rate_deg_s >= th.detumble_reentry_rate_deg_s:
                return self._transition(AOCSMode.DETUMBLE, t, "Rate exceeded detumble reentry")
            sun_ok = (signals.sun_error_deg <= th.sun_acq_exit_error_deg) or (
                not signals.sun_visible and signals.star_tracker_valid
            )
            ready = (
                sun_ok
                and signals.body_rate_deg_s <= th.sun_acq_exit_rate_deg_s
                and signals.battery_soc >= th.low_soc_exit
            )
            if self._check_dwell("sun_acq_exit", ready, t, th.sun_acq_dwell_s):
                if (
                    signals.star_tracker_valid
                    and signals.pointing_error_deg <= th.coarse_nadir_exit_error_deg
                    and signals.commanded_mode != AOCSMode.COARSE_NADIR
                ):
                    return self._transition(
                        AOCSMode.FINE_NADIR, t, "Sun acquired & ST valid -> FINE_NADIR"
                    )
                return self._transition(
                    AOCSMode.COARSE_NADIR, t, "Sun acquired -> COARSE_NADIR"
                )
            return mode

        if mode == AOCSMode.COARSE_NADIR:
            if signals.body_rate_deg_s >= th.detumble_reentry_rate_deg_s:
                return self._transition(AOCSMode.DETUMBLE, t, "Rate exceeded detumble reentry")
            if signals.rw_saturation_fraction >= th.rw_saturation_enter_fraction:
                return self._transition(
                    AOCSMode.MOMENTUM_UNLOAD, t, "Reaction wheel saturation threshold reached"
                )
            fine_ready = (
                signals.star_tracker_valid
                and signals.pointing_error_deg <= th.coarse_nadir_exit_error_deg
                and signals.body_rate_deg_s <= th.coarse_nadir_exit_rate_deg_s
                and signals.commanded_mode != AOCSMode.COARSE_NADIR
            )
            if self._check_dwell("coarse_to_fine", fine_ready, t, th.coarse_nadir_dwell_s):
                return self._transition(AOCSMode.FINE_NADIR, t, "Fine pointing criteria met")
            return mode

        if mode == AOCSMode.FINE_NADIR:
            if signals.body_rate_deg_s >= th.detumble_reentry_rate_deg_s:
                return self._transition(AOCSMode.DETUMBLE, t, "Rate exceeded detumble reentry")
            if signals.rw_saturation_fraction >= th.rw_saturation_enter_fraction:
                return self._transition(
                    AOCSMode.MOMENTUM_UNLOAD, t, "Reaction wheel saturation threshold reached"
                )
            if signals.commanded_mode == AOCSMode.TARGET_TRACK and signals.star_tracker_valid:
                return self._transition(AOCSMode.TARGET_TRACK, t, "Target tracking commanded")
            if (
                not signals.star_tracker_valid
                and signals.pointing_error_deg > th.fine_nadir_max_error_deg
            ):
                return self._transition(
                    AOCSMode.COARSE_NADIR, t, "Lost ST lock and exceeded fine error guard"
                )
            return mode

        if mode == AOCSMode.TARGET_TRACK:
            if signals.body_rate_deg_s >= th.detumble_reentry_rate_deg_s:
                return self._transition(AOCSMode.DETUMBLE, t, "Rate exceeded detumble reentry")
            if signals.rw_saturation_fraction >= th.rw_saturation_enter_fraction:
                return self._transition(
                    AOCSMode.MOMENTUM_UNLOAD, t, "Reaction wheel saturation threshold reached"
                )
            if signals.commanded_mode == AOCSMode.FINE_NADIR:
                return self._transition(AOCSMode.FINE_NADIR, t, "Return to fine nadir commanded")
            if (
                not signals.star_tracker_valid
                and signals.pointing_error_deg > th.target_track_max_error_deg
            ):
                return self._transition(
                    AOCSMode.COARSE_NADIR, t, "Target track degraded without ST"
                )
            return mode

        if mode == AOCSMode.MOMENTUM_UNLOAD:
            if signals.body_rate_deg_s >= th.detumble_reentry_rate_deg_s:
                return self._transition(AOCSMode.DETUMBLE, t, "Rate exceeded detumble reentry")
            unloaded = signals.rw_saturation_fraction <= th.rw_saturation_exit_fraction
            if self._check_dwell("unload_exit", unloaded, t, th.unload_dwell_s):
                target = self.previous_nominal_mode
                if target == AOCSMode.FINE_NADIR and not signals.star_tracker_valid:
                    target = AOCSMode.COARSE_NADIR
                return self._transition(target, t, "Reaction wheel momentum unloaded")
            return mode

        return mode
