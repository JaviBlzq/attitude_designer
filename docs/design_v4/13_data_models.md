# 13 — Data Models & Schemas

## 1. Overview & Architectural Role

To maintain clean decoupling across the 7 application domains defined in Doc 03, all state, configuration, and computed solutions in `STK Attitude Designer v4.0` are represented by strongly typed Python `dataclasses`.

This document defines:
1. Input Configuration Models (Orbit, Sensor, FMC, ADCS Actuators).
2. Solution Data Models (Ephemeris, Attitude Kinematics, Mission Geometry, Actuator Telemetry).
3. Serialization rules and JSON schemas.
4. Type safety contracts and validation invariants.

---

## 2. Configuration Data Models

```python
# src/attitude_designer/models/config.py
from dataclasses import dataclass, field, asdict
from enum import Enum
from datetime import datetime, timezone
from typing import Optional, List, Tuple
import numpy as np

class OrbitType(str, Enum):
    TLE = "tle"
    KEPLERIAN = "keplerian"

@dataclass
class TLEDefinition:
    name: str = "ISS (ZARYA)"
    line1: str = "1 25544U 98067A   23264.44426574  .00014316  00000+0  25983-3 0  9993"
    line2: str = "2 25544  51.6433 211.2386 0004383 147.2458 285.9328 15.50058764416398"

@dataclass
class KeplerianElements:
    semi_major_axis_km: float = 6939.137    # a [km] (561 km altitude circular)
    eccentricity: float = 0.0001            # e [-]
    inclination_deg: float = 97.60          # i [deg] (SSO inclination)
    raan_deg: float = 120.0                 # Omega [deg]
    arg_perigee_deg: float = 0.0            # omega [deg]
    true_anomaly_deg: float = 0.0           # nu_0 [deg]

@dataclass
class OrbitDefinition:
    orbit_type: OrbitType = OrbitType.KEPLERIAN
    tle: TLEDefinition = field(default_factory=TLEDefinition)
    keplerian: KeplerianElements = field(default_factory=KeplerianElements)
    epoch_utc: datetime = field(default_factory=lambda: datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc))
    duration_s: float = 60.0
    step_s: float = 0.1

class SensorGeometryType(str, Enum):
    RECTANGULAR = "rectangular"
    CONICAL = "conical"

@dataclass
class SensorDefinition:
    name: str = "High-Resolution Optical"
    geometry_type: SensorGeometryType = SensorGeometryType.RECTANGULAR
    
    # Rectangular parameters
    fov_cross_track_deg: float = 1.5
    fov_along_track_deg: float = 0.5
    
    # Conical parameters
    fov_cone_half_angle_deg: float = 5.0
    conical_resolution: int = 32
    
    # Mounting offsets relative to body frame
    mount_roll_deg: float = 0.0
    mount_pitch_deg: float = 0.0
    mount_yaw_deg: float = 0.0
    mount_offset_m: Tuple[float, float, float] = (0.0, 0.0, 0.0)

class FMCMode(str, Enum):
    OFF = "off"
    SLOWDOWN = "slowdown"
    GROUND_LOCK = "ground_lock"

@dataclass
class FMCConfig:
    enabled: bool = True
    mode: FMCMode = FMCMode.SLOWDOWN
    slowdown_factor: float = 0.70           # s in [0.0, 1.0]
    t_start: float = 10.0                   # Start of FMC window [s]
    t_end: float = 40.0                     # End of FMC window [s]
    t_ramp: float = 3.0                     # Smooth transition ramp [s]
    max_pitch_deg: float = 30.0             # Pitch safety constraint [deg]

@dataclass
class ReactionWheelConfig:
    num_wheels: int = 4
    spin_axes: List[List[float]] = field(default_factory=lambda: [
        [0.57735,  0.57735, -0.57735, -0.57735],
        [0.57735, -0.57735, -0.57735,  0.57735],
        [0.57735,  0.57735,  0.57735,  0.57735],
    ])  # 3x4 Pyramid
    inertia_kg_m2: float = 0.001
    max_torque_nm: float = 0.050
    max_momentum_nms: float = 1.00
    max_rpm: float = 6000.0

@dataclass
class ADCSHardwareConfig:
    spacecraft_inertia: List[List[float]] = field(default_factory=lambda: [
        [4.0, 0.0, 0.0],
        [0.0, 5.0, 0.0],
        [0.0, 0.0, 3.0],
    ])  # kg*m^2
    rw_config: ReactionWheelConfig = field(default_factory=ReactionWheelConfig)
```

---

## 3. Computed Solution Data Models

```python
# src/attitude_designer/models/solution.py
from dataclasses import dataclass
from typing import List, Tuple, Optional
import numpy as np

@dataclass
class OrbitEphemeris:
    time_s: np.ndarray                 # Shape (N,)
    r_teme: np.ndarray                 # Shape (N, 3), [m]
    v_teme: np.ndarray                 # Shape (N, 3), [m/s]
    r_ecef: np.ndarray                 # Shape (N, 3), [m]
    v_ecef: np.ndarray                 # Shape (N, 3), [m/s]
    ssp_lat_deg: np.ndarray            # Shape (N,), [-90, +90]
    ssp_lon_deg: np.ndarray            # Shape (N,), [-180, +180]
    altitude_km: np.ndarray            # Shape (N,), [km]

@dataclass
class AttitudeKinematicsSolution:
    time_s: np.ndarray                 # Shape (N,)
    r_prog_vvlh: np.ndarray            # Shape (N, 3, 3)
    r_final_vvlh: np.ndarray           # Shape (N, 3, 3)
    quaternions: np.ndarray            # Shape (N, 4) [qx, qy, qz, qw]
    euler_angles_deg: np.ndarray       # Shape (N, 3) [roll, pitch, yaw]
    omega_body_rad_s: np.ndarray       # Shape (N, 3) [p, q, r]
    alpha_body_rad_s2: np.ndarray      # Shape (N, 3) [p_dot, q_dot, r_dot]

@dataclass
class ADCSFeasibilityReport:
    is_feasible: bool
    status: str                        # "FEASIBLE", "MARGINAL", "INFEASIBLE"
    min_overall_margin_pct: float
    min_torque_margin_pct: float
    min_momentum_margin_pct: float
    min_rpm_margin_pct: float
    limiting_component: str
    max_recommended_slowdown: float
    usable_science_duration_s: float
    wheel_torques_nm: np.ndarray       # Shape (N, M)
    wheel_momentums_nms: np.ndarray    # Shape (N, M)
    wheel_rpms: np.ndarray             # Shape (N, M)

@dataclass
class GroundGeometrySolution:
    time_s: np.ndarray                 # Shape (N,)
    boresight_ecef: np.ndarray         # Shape (N, 3)
    boresight_lat_deg: np.ndarray      # Shape (N,)
    boresight_lon_deg: np.ndarray      # Shape (N,)
    slant_range_km: np.ndarray         # Shape (N,)
    off_nadir_deg: np.ndarray          # Shape (N,)
    ground_speed_km_s: np.ndarray      # Shape (N,)
    swath_width_km: np.ndarray         # Shape (N,)
    footprint_polygons: List[List[Tuple[float, float]]] # N list of [(lat, lon)]
    is_on_earth: np.ndarray            # Shape (N,), boolean flags

@dataclass
class MissionGeometrySolution:
    ephemeris: OrbitEphemeris
    attitude: AttitudeKinematicsSolution
    geometry: GroundGeometrySolution
    adcs: ADCSFeasibilityReport
```

---

## 4. Serialization & Type Invariants

### 4.1 Serialization Rules
- All dataclasses implement `.to_dict()` and `.from_dict(d: dict)` for seamless JSON serialization.
- NumPy arrays in solution models are serialized to base64 or nested float lists when exporting to project files.
- `datetime` objects are strictly ISO-8601 UTC formatted strings (`YYYY-MM-DDTHH:MM:SSZ`).
- Enumerations serialize to lowercase string values.

### 4.2 Type Invariants & Validation Constraints
| Model | Field | Invariant / Validation Rule | Violation Action |
|:---|:---|:---|:---|
| `KeplerianElements` | `semi_major_axis_km` | $a > 6378.137\text{ km}$ ($h > 0$) | Raise `ValueError("Orbit intersects Earth")` |
| `KeplerianElements` | `eccentricity` | $0.0 \le e < 1.0$ | Raise `ValueError("Eccentricity must be elliptic [0, 1)")` |
| `KeplerianElements` | `inclination_deg` | $0.0^\circ \le i \le 180.0^\circ$ | Clamp or raise `ValueError` |
| `FMCConfig` | `slowdown_factor` | $0.0 \le s \le 1.0$ | Clamp to $[0.0, 1.0]$ |
| `FMCConfig` | `t_start`, `t_end` | $0.0 \le t_{\text{start}} < t_{\text{end}} \le \text{duration}$ | Raise `ValueError("Invalid FMC time window")` |
| `FMCConfig` | `t_ramp` | $2 \cdot t_{\text{ramp}} \le (t_{\text{end}} - t_{\text{start}})$ | Adjust $t_{\text{ramp}} = (t_{\text{end}} - t_{\text{start}}) / 2$ |
| `SensorDefinition` | `fov_cross_track_deg` | $0.01^\circ \le \text{FOV} < 180.0^\circ$ | Raise `ValueError` |
| `ReactionWheelConfig`| `spin_axes` | Rank of matrix $\mathbf{A}$ must be 3 | Raise `ValueError("Actuator assembly cannot span 3D space")` |
| `ADCSHardwareConfig`| `spacecraft_inertia` | Positive-definite matrix ($\det(\mathbf{I}) > 0$) | Raise `ValueError("Inertia matrix must be positive-definite")` |

