"""Validated WGS72 TLE wrapper around Brandon Rhodes' Vallado SGP4 package."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import calendar

import numpy as np
from numpy.typing import NDArray
from sgp4.api import SGP4_ERRORS, Satrec, WGS72
from sgp4.conveniences import sat_epoch_datetime
from sgp4.earth_gravity import wgs72
from sgp4.io import twoline2rv

from ..domain.orbit import OrbitStateSeries, TLEOrbitDefinition
from .base import OrbitPropagator, validate_times
from .time_utils import add_seconds_to_julian, datetime_to_julian_split


class TLEValidationError(ValueError):
    """The fixed-column TLE input is malformed or semantically inconsistent."""


class SGP4PropagationError(RuntimeError):
    def __init__(self, code: int, time_s: float, message: str):
        self.code = code
        self.time_s = time_s
        super().__init__(f"SGP4 error {code} at t={time_s:.9g} s: {message}")


@dataclass(frozen=True)
class TLEMetadata:
    norad_catalog_id: int
    epoch_utc: datetime
    inclination_deg: float
    eccentricity: float
    raan_deg: float
    arg_perigee_deg: float
    mean_anomaly_deg: float
    mean_motion_rev_day: float
    bstar_inverse_earth_radii: float


def _validate_tle_envelope(line1: str, line2: str) -> None:
    """Validate fixed-width ASCII, checksums, matching IDs and day-of-year epoch."""
    for number, line in ((1, line1), (2, line2)):
        try:
            line.encode("ascii")
        except UnicodeEncodeError as exc:
            raise TLEValidationError(f"TLE line {number} must contain ASCII only") from exc
        if len(line) != 69 or not line.startswith(f"{number} "):
            raise TLEValidationError(f"TLE line {number} must be exactly 69 fixed columns")
        checksum = sum(
            int(char) if char.isdigit() else 1 if char == "-" else 0 for char in line[:68]
        )
        if not line[68].isdigit() or checksum % 10 != int(line[68]):
            raise TLEValidationError(f"TLE line {number} checksum is invalid")
    if line1[2:7] != line2[2:7]:
        raise TLEValidationError("TLE lines have different satellite catalog identifiers")
    try:
        short_year = int(line1[18:20])
        epoch_year = 1900 + short_year if short_year >= 57 else 2000 + short_year
        epoch_day = float(line1[20:32])
    except ValueError as exc:
        raise TLEValidationError("TLE epoch is malformed") from exc
    maximum_day = 366 if calendar.isleap(epoch_year) else 365
    if not 1.0 <= epoch_day < maximum_day + 1.0:
        raise TLEValidationError(f"TLE epoch day is invalid for {epoch_year}")


class SGP4Propagator(OrbitPropagator):
    """SGP4 states are TEME km/km/s converted immediately to internal SI units."""

    def __init__(self, definition: TLEOrbitDefinition):
        self.definition = definition
        try:
            _validate_tle_envelope(definition.line1, definition.line2)
            # Strict Python parsing catches fixed-column defects the fast wrapper omits.
            twoline2rv(definition.line1, definition.line2, wgs72)
            self._satellite = Satrec.twoline2rv(definition.line1, definition.line2, WGS72)
        except (AssertionError, TypeError, ValueError) as exc:
            raise TLEValidationError(f"Malformed TLE: {exc}") from exc
        if self._satellite.satnum <= 0 or not np.isfinite(self._satellite.jdsatepoch):
            raise TLEValidationError("TLE has an invalid catalog identifier or epoch")

    @property
    def metadata(self) -> TLEMetadata:
        satellite = self._satellite
        return TLEMetadata(
            satellite.satnum,
            sat_epoch_datetime(satellite),
            float(np.rad2deg(satellite.inclo)),
            float(satellite.ecco),
            float(np.rad2deg(satellite.nodeo)),
            float(np.rad2deg(satellite.argpo)),
            float(np.rad2deg(satellite.mo)),
            float(satellite.no_kozai * 1440.0 / (2 * np.pi)),
            float(satellite.bstar),
        )

    def propagate(self, times_s: NDArray[np.float64], epoch_utc: datetime) -> OrbitStateSeries:
        times = validate_times(times_s)
        jd, fraction = datetime_to_julian_split(epoch_utc)
        jd_array, fraction_array = add_seconds_to_julian(jd, fraction, times)
        errors, position_km, velocity_km_s = self._satellite.sgp4_array(jd_array, fraction_array)
        failed = np.flatnonzero(errors)
        if len(failed):
            index = int(failed[0])
            code = int(errors[index])
            raise SGP4PropagationError(
                code,
                float(times[index]),
                SGP4_ERRORS.get(code, "unknown propagation failure"),
            )
        return self._finish(times, epoch_utc, position_km * 1000.0, velocity_km_s * 1000.0)
