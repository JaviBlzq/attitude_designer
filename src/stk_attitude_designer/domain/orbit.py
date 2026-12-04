"""Typed orbit inputs and immutable propagated state shared by v4 domains."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any

import numpy as np
from numpy.typing import NDArray

from ..geometry.wgs84 import WGS84_A


class OrbitType(str, Enum):
    TLE = "tle"
    J2_SECULAR = "j2_secular"
    J2_NUMERICAL = "j2_numerical"
    KEPLERIAN = "keplerian"


def require_utc(value: datetime, name: str = "epoch") -> datetime:
    """Return a UTC datetime, rejecting naive values instead of assuming local time."""
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be a timezone-aware datetime")
    return value.astimezone(timezone.utc)


def parse_utc(value: str, name: str = "epoch") -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty ISO-8601 string")
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        return require_utc(datetime.fromisoformat(normalized), name)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid {name}: {value!r}") from exc


@dataclass(frozen=True)
class TLEOrbitDefinition:
    line1: str
    line2: str
    name: str = "TLE satellite"

    def __post_init__(self) -> None:
        if not isinstance(self.line1, str) or not isinstance(self.line2, str):
            raise ValueError("TLE lines must be strings")  # noqa: TRY004 - public validation contract
        if not self.name.strip():
            raise ValueError("TLE satellite name cannot be empty")

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "line1": self.line1, "line2": self.line2}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TLEOrbitDefinition:
        return cls(str(data["line1"]), str(data["line2"]), str(data.get("name", "TLE satellite")))


@dataclass(frozen=True)
class KeplerianOrbitDefinition:
    semi_major_axis_m: float = WGS84_A + 561000.0
    eccentricity: float = 0.0001
    inclination_deg: float = 97.6
    raan_deg: float = 120.0
    arg_perigee_deg: float = 0.0
    mean_anomaly_deg: float = 0.0

    def __post_init__(self) -> None:
        values = np.array(
            [
                self.semi_major_axis_m,
                self.eccentricity,
                self.inclination_deg,
                self.raan_deg,
                self.arg_perigee_deg,
                self.mean_anomaly_deg,
            ]
        )
        if not np.all(np.isfinite(values)):
            raise ValueError("Keplerian elements must be finite")
        if self.semi_major_axis_m <= WGS84_A:
            raise ValueError("Semi-major axis must be greater than WGS84 equatorial radius")
        if not 0.0 <= self.eccentricity < 1.0:
            raise ValueError("Eccentricity must be elliptic in [0, 1)")
        if self.semi_major_axis_m * (1.0 - self.eccentricity) <= WGS84_A:
            raise ValueError("Keplerian orbit intersects the WGS84 equatorial radius")
        if not 0.0 <= self.inclination_deg <= 180.0:
            raise ValueError("Inclination must lie in [0, 180] degrees")

    def to_dict(self) -> dict[str, float]:
        return {
            "semi_major_axis_m": self.semi_major_axis_m,
            "eccentricity": self.eccentricity,
            "inclination_deg": self.inclination_deg,
            "raan_deg": self.raan_deg,
            "arg_perigee_deg": self.arg_perigee_deg,
            "mean_anomaly_deg": self.mean_anomaly_deg,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> KeplerianOrbitDefinition:
        return cls(**{key: float(value) for key, value in data.items()})


@dataclass(frozen=True)
class OrbitDefinition:
    orbit_type: OrbitType
    epoch_utc: datetime
    tle: TLEOrbitDefinition | None = None
    keplerian: KeplerianOrbitDefinition | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "epoch_utc", require_utc(self.epoch_utc, "scenario epoch"))
        if self.orbit_type == OrbitType.TLE and self.tle is None:
            raise ValueError("TLE orbit requires a TLE definition")
        if self.orbit_type != OrbitType.TLE and self.keplerian is None:
            raise ValueError("Keplerian orbit requires orbital elements")

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "orbit_type": self.orbit_type.value,
            "epoch_utc": self.epoch_utc.isoformat().replace("+00:00", "Z"),
        }
        if self.tle is not None:
            result["tle"] = self.tle.to_dict()
        if self.keplerian is not None:
            result["keplerian"] = self.keplerian.to_dict()
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> OrbitDefinition:
        return cls(
            OrbitType(data["orbit_type"]),
            parse_utc(data["epoch_utc"], "scenario epoch"),
            TLEOrbitDefinition.from_dict(data["tle"]) if data.get("tle") is not None else None,
            (
                KeplerianOrbitDefinition.from_dict(data["keplerian"])
                if data.get("keplerian") is not None
                else None
            ),
        )


def _readonly(array: NDArray[np.float64], shape: tuple[int, ...], name: str) -> NDArray[np.float64]:
    value = np.asarray(array, dtype=np.float64)
    if value.shape != shape or not np.all(np.isfinite(value)):
        raise ValueError(f"{name} must be finite with shape {shape}")
    return np.frombuffer(np.ascontiguousarray(value).tobytes(), dtype=np.float64).reshape(shape)


@dataclass(frozen=True)
class OrbitStateSeries:
    """One common mission timebase with TEME, Earth-fixed and local-frame states."""

    time_s: NDArray[np.float64]
    datetime_utc: tuple[datetime, ...]
    r_teme_m: NDArray[np.float64]
    v_teme_m_s: NDArray[np.float64]
    r_ecef_m: NDArray[np.float64]
    v_ecef_m_s: NDArray[np.float64]
    lat_deg: NDArray[np.float64]
    lon_deg: NDArray[np.float64]
    alt_m: NDArray[np.float64]
    r_ecef_to_vvlh: NDArray[np.float64]

    def __post_init__(self) -> None:
        time_s = np.asarray(self.time_s, dtype=np.float64)
        if time_s.ndim != 1 or len(time_s) == 0 or not np.all(np.isfinite(time_s)):
            raise ValueError("Orbit time must be a non-empty finite 1D array")
        if len(time_s) > 1 and not np.all(np.diff(time_s) > 0):
            raise ValueError("Orbit times must be strictly increasing")
        n = len(time_s)
        times = tuple(require_utc(value, "sample time") for value in self.datetime_utc)
        if len(times) != n:
            raise ValueError("datetime_utc length must match time_s")
        object.__setattr__(self, "datetime_utc", times)
        for name, shape in (
            ("time_s", (n,)),
            ("r_teme_m", (n, 3)),
            ("v_teme_m_s", (n, 3)),
            ("r_ecef_m", (n, 3)),
            ("v_ecef_m_s", (n, 3)),
            ("lat_deg", (n,)),
            ("lon_deg", (n,)),
            ("alt_m", (n,)),
            ("r_ecef_to_vvlh", (n, 3, 3)),
        ):
            object.__setattr__(self, name, _readonly(getattr(self, name), shape, name))
        identity = self.r_ecef_to_vvlh @ np.swapaxes(self.r_ecef_to_vvlh, 1, 2)
        if np.any(self.lon_deg < -180.0) or np.any(self.lon_deg >= 180.0):
            raise ValueError("Wrapped longitude must lie in [-180, 180)")
        if not np.allclose(identity, np.eye(3), atol=1e-13, rtol=0):
            raise ValueError("Local orbital frames must be orthonormal")
        if not np.allclose(np.linalg.det(self.r_ecef_to_vvlh), 1.0, atol=1e-13, rtol=0):
            raise ValueError("Local orbital frames must be right-handed")

    @property
    def lon_unwrapped_deg(self) -> NDArray[np.float64]:
        """Continuous longitude for analysis; stored longitude remains map-ready."""
        return np.rad2deg(np.unwrap(np.deg2rad(self.lon_deg)))
