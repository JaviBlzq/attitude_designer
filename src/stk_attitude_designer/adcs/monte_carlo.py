"""Reproducible lightweight uncertainty propagation for preliminary ADCS."""

from __future__ import annotations

import logging
from copy import copy
from dataclasses import dataclass, field
from enum import Enum

import numpy as np
from numpy.typing import NDArray

from ..domain.solution import AttitudeSolution
from .allocation import prepare_wheel_allocation
from .analysis import analyze_adcs
from .config import AdcsConfig
from .inertia import InertiaMode
from .payload import off_nadir_timeline

logger = logging.getLogger(__name__)


class DistributionType(str, Enum):
    FIXED = "fixed"
    NORMAL = "normal"
    UNIFORM = "uniform"


@dataclass
class DistributionSpec:
    distribution: DistributionType = DistributionType.FIXED
    fractional_spread: float = 0.0


@dataclass
class MonteCarloConfig:
    runs: int = 100
    seed: int = 12345
    uncertainties: dict[str, DistributionSpec] = field(default_factory=dict)

    def validate(self) -> None:
        if self.runs not in (10, 50, 100, 500, 1000):
            raise ValueError("Monte Carlo run count must be 10, 50, 100, 500, or 1000")
        if any(spec.fractional_spread < 0 for spec in self.uncertainties.values()):
            raise ValueError("Uncertainty spreads cannot be negative")


@dataclass(frozen=True)
class MonteCarloResult:
    metrics: dict[str, NDArray[np.float64]]
    classifications: tuple[str, ...]
    statistics: dict[str, dict[str, float]]
    pass_fraction: float
    warning_fraction: float
    failure_fraction: float
    exceedance_fractions: dict[str, float]
    seed: int


def _factor(rng: np.random.Generator, spec: DistributionSpec) -> float:
    if spec.distribution == DistributionType.NORMAL:
        return float(1.0 + rng.normal(0.0, spec.fractional_spread))
    if spec.distribution == DistributionType.UNIFORM:
        return float(1.0 + rng.uniform(-spec.fractional_spread, spec.fractional_spread))
    return 1.0


def _perturb(
    config: AdcsConfig, rng: np.random.Generator, specs: dict[str, DistributionSpec]
) -> None:
    inertia_names = {"Ixx": "ixx_kgm2", "Iyy": "iyy_kgm2", "Izz": "izz_kgm2"}
    for key, attr in inertia_names.items():
        if key in specs:
            setattr(config.inertia, attr, getattr(config.inertia, attr) * _factor(rng, specs[key]))
    for wheel in config.wheels:
        mappings = {
            "initial_wheel_speed": "initial_speed_rpm",
            "wheel_torque_capability": "max_torque_Nm",
            "wheel_inertia": "wheel_inertia_kgm2",
        }
        for key, attr in mappings.items():
            if key in specs:
                setattr(wheel, attr, getattr(wheel, attr) * _factor(rng, specs[key]))
    if "disturbance_torque" in specs:
        factor = _factor(rng, specs["disturbance_torque"])
        config.disturbance.constant_Nm = [v * factor for v in config.disturbance.constant_Nm]
        config.disturbance.sinusoidal_amplitude_Nm = [
            v * factor for v in config.disturbance.sinusoidal_amplitude_Nm
        ]
    if "settling_threshold" in specs:
        factor = _factor(rng, specs["settling_threshold"])
        config.settling.rate_threshold_deg_s *= factor
        config.settling.accel_threshold_deg_s2 *= factor
    if "pointing_error_terms" in specs:
        factor = _factor(rng, specs["pointing_error_terms"])
        for attr in (
            "star_tracker_arcsec",
            "gyro_arcsec",
            "control_arcsec",
            "alignment_arcsec",
            "thermoelastic_arcsec",
            "jitter_rms_arcsec",
        ):
            setattr(config.pointing, attr, getattr(config.pointing, attr) * factor)


def _copy_for_run(config: AdcsConfig) -> AdcsConfig:
    """Copy only objects that uncertainty propagation may mutate."""
    varied = copy(config)
    # Uncertainties describe the effective body tensor, including geometry mode.
    varied.inertia = copy(config.effective_inertia())
    varied.inertia_mode = InertiaMode.MANUAL
    varied.wheels = [copy(wheel) for wheel in config.wheels]
    varied.disturbance = copy(config.disturbance)
    varied.settling = copy(config.settling)
    varied.pointing = copy(config.pointing)
    return varied


def run_monte_carlo(
    attitude: AttitudeSolution,
    adcs_config: AdcsConfig,
    config: MonteCarloConfig,
    boresight_axis: str = "+Z",
) -> MonteCarloResult:
    config.validate()
    rng = np.random.default_rng(config.seed)
    names = (
        "peak_body_torque_Nm",
        "peak_wheel_torque_Nm",
        "peak_wheel_speed_rpm",
        "peak_wheel_momentum_Nms",
        "minimum_actuator_margin_fraction",
        "payload_usable_fraction",
        "maneuver_duration_s",
    )
    values = {name: np.full(config.runs, np.nan) for name in names}
    classes: list[str] = []
    exceed = {"wheel_torque": 0, "wheel_speed": 0, "wheel_momentum": 0, "pointing": 0}
    prepared_allocation = prepare_wheel_allocation(adcs_config.wheels)
    prepared_off_nadir = off_nadir_timeline(attitude, boresight_axis)
    for index in range(config.runs):
        varied = _copy_for_run(adcs_config)
        _perturb(varied, rng, config.uncertainties)
        try:
            result = analyze_adcs(
                attitude,
                varied,
                boresight_axis,
                prepared_allocation=prepared_allocation,
                prepared_off_nadir_deg=prepared_off_nadir,
            )
            for name in names:
                values[name][index] = (
                    float(attitude.time_s[-1] - attitude.time_s[0])
                    if name == "maneuver_duration_s"
                    else float(result.summary_metrics[name])
                )
            torque_fail = float(result.summary_metrics["minimum_torque_margin_fraction"]) < 0
            speed_fail = float(result.summary_metrics["minimum_speed_margin_fraction"]) < 0
            momentum_fail = float(result.summary_metrics["minimum_momentum_margin_fraction"]) < 0
            pointing_fail = bool(np.any(result.jitter_arcsec > varied.payload.max_jitter_arcsec))
            exceed["wheel_torque"] += torque_fail
            exceed["wheel_speed"] += speed_fail
            exceed["wheel_momentum"] += momentum_fail
            exceed["pointing"] += pointing_fail
            failed = torque_fail or speed_fail or momentum_fail
            low = (
                float(result.summary_metrics["minimum_actuator_margin_fraction"])
                < varied.warning_margin_fraction
            )
            classes.append(
                "FAIL"
                if failed
                else "WARNING"
                if low or pointing_fail or bool(result.warnings)
                else "PASS"
            )
        except (ValueError, np.linalg.LinAlgError):
            classes.append("FAIL")
    statistics = {
        name: {
            "mean": float(np.nanmean(series)),
            "median": float(np.nanmedian(series)),
            "std": float(np.nanstd(series)),
            "p5": float(np.nanpercentile(series, 5)),
            "p50": float(np.nanpercentile(series, 50)),
            "p95": float(np.nanpercentile(series, 95)),
        }
        for name, series in values.items()
        if np.any(np.isfinite(series))
    }
    return MonteCarloResult(
        values,
        tuple(classes),
        statistics,
        classes.count("PASS") / config.runs,
        classes.count("WARNING") / config.runs,
        classes.count("FAIL") / config.runs,
        {name: count / config.runs for name, count in exceed.items()},
        config.seed,
    )
