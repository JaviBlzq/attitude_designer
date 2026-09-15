"""Analytical symmetric, jerk-limited trajectory with up to seven phases."""

from __future__ import annotations

from dataclasses import dataclass
import typing

import numpy as np
from numpy.typing import NDArray

from .._compat import compat_zip as zip
from .base import MotionSample, checked_times


@dataclass(frozen=True)
class SCurveProfile:
    start_deg: float
    end_deg: float
    max_rate_deg_s: float
    max_accel_deg_s2: float
    max_jerk_deg_s3: float
    requested_duration_s: typing.Optional[float] = None

    def __post_init__(self) -> None:
        if min(self.max_rate_deg_s, self.max_accel_deg_s2, self.max_jerk_deg_s3) <= 0:
            raise ValueError("S-curve rate, acceleration and jerk limits must be positive")

    @property
    def phase_durations(self) -> tuple[float, ...]:
        d = abs(self.end_deg - self.start_deg)
        if d == 0:
            return (0, 0, 0, max(self.requested_duration_s or 1e-9, 1e-9), 0, 0, 0)
        v, a, j = self.max_rate_deg_s, self.max_accel_deg_s2, self.max_jerk_deg_s3
        tj_a = a / j
        # Velocity may prevent reaching acceleration before distance is considered.
        if v < a * a / j:
            tj_v = np.sqrt(v / j)
            ta_v = 0.0
        else:
            tj_v = tj_a
            ta_v = v / a - tj_v
        d_at_v = v * (2 * tj_v + ta_v)
        if d >= d_at_v - 1e-13:
            tj, ta, tv = tj_v, ta_v, max(0.0, (d - d_at_v) / v)
        else:
            d_at_a = 2 * a**3 / j**2
            if d >= d_at_a - 1e-13:
                tj = tj_a
                ta = (-3 * tj + np.sqrt(tj * tj + 4 * d / a)) / 2
                tv = 0.0
            else:
                tj = (d / (2 * j)) ** (1 / 3)
                ta = tv = 0.0
        phases = [tj, ta, tj, tv, tj, ta, tj]
        minimum = sum(phases)
        if self.requested_duration_s is not None:
            if self.requested_duration_s + 1e-12 < minimum:
                raise ValueError(
                    f"Requested duration {self.requested_duration_s:g}s is below minimum {minimum:g}s"
                )
            # Uniform time dilation preserves the seven-phase shape and lowers all limits.
            scale = self.requested_duration_s / minimum
            phases = [x * scale for x in phases]
        return tuple(float(x) for x in phases)

    @property
    def duration_s(self) -> float:
        return sum(self.phase_durations)

    def evaluate(self, time_s: NDArray[np.float64]) -> MotionSample:
        t = checked_times(time_s, self.duration_s)
        d = self.end_deg - self.start_deg
        if d == 0:
            z = np.zeros_like(t)
            return MotionSample(np.full_like(t, self.start_deg), z, z, z)
        phases = self.phase_durations
        base_minimum = sum(
            SCurveProfile(
                self.start_deg,
                self.end_deg,
                self.max_rate_deg_s,
                self.max_accel_deg_s2,
                self.max_jerk_deg_s3,
            ).phase_durations
        )
        scale = self.duration_s / base_minimum
        jerk_mag = self.max_jerk_deg_s3 / scale**3
        sign = np.sign(d)
        jerks = np.array([1, 0, -1, 0, -1, 0, 1], float) * jerk_mag * sign
        starts = np.cumsum((0.0, *phases[:-1]))
        p0 = self.start_deg
        v0 = a0 = 0.0
        positions: list[float] = []
        velocities: list[float] = []
        accels: list[float] = []
        for duration, jj in zip(phases, jerks, strict=True):
            positions.append(p0)
            velocities.append(v0)
            accels.append(a0)
            p0 += v0 * duration + 0.5 * a0 * duration**2 + jj * duration**3 / 6
            v0 += a0 * duration + 0.5 * jj * duration**2
            a0 += jj * duration
        angle = np.empty_like(t)
        rate = np.empty_like(t)
        accel = np.empty_like(t)
        jerk = np.empty_like(t)
        for i, (start, duration, jj) in enumerate(zip(starts, phases, jerks, strict=True)):
            mask = (t >= start) & (t < start + duration)
            tau = t[mask] - start
            angle[mask] = (
                positions[i] + velocities[i] * tau + 0.5 * accels[i] * tau**2 + jj * tau**3 / 6
            )
            rate[mask] = velocities[i] + accels[i] * tau + 0.5 * jj * tau**2
            accel[mask] = accels[i] + jj * tau
            jerk[mask] = jj
        end = t >= self.duration_s - 1e-14
        angle[end] = self.end_deg
        rate[end] = 0
        accel[end] = 0
        jerk[end] = 0
        return MotionSample(
            angle, rate, accel, jerk, tuple(float(x) for x in np.cumsum(phases)[:-1])
        )
