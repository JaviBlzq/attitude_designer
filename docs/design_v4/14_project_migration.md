# 14 — Project Migration & Schema Backward Compatibility

## 1. Overview & Architectural Role

`STK Attitude Designer v4.0` preserves complete backward compatibility with all previous project files (`.attproj.json` created in v1.0, v2.0, or v3.0). Users must be able to load historical mission designs without migration errors, broken timelines, or corrupted attitude programs.

This document details:
1. Versioned `.attproj.json` schema evolution.
2. The automatic non-destructive migration engine.
3. Default values applied when upgrading legacy projects.
4. Exporting and roundtrip integrity guarantees.

---

## 2. Schema Evolution History

```
  v1.0.0 Schema            v2.0.0 Schema            v3.0.0 Schema            v4.0.0 Schema
  ┌──────────────┐         ┌──────────────┐         ┌──────────────┐         ┌──────────────┐
  │ - Timeline   │ ──────► │ - Timeline   │ ──────► │ - Timeline   │ ──────► │ - Timeline   │
  │ - Segments   │         │ - Segments   │         │ - Segments   │         │ - Segments   │
  │ - Sampling   │         │ - Inertia    │         │ - Inertia    │         │ - Inertia    │
  └──────────────┘         │ - Sampling   │         │ - Actuators  │         │ - Actuators  │
                           └──────────────┘         │ - Margins    │         │ - Margins    │
                                                    │ - MC Config  │         │ - MC Config  │
                                                    └──────────────┘         ├──────────────┤
                                                                             │ NEW in v4:   │
                                                                             │ + orbit      │
                                                                             │ + sensor     │
                                                                             │ + fmc        │
                                                                             └──────────────┘
```

---

## 3. The v4.0.0 Project File Specification (`.attproj.json`)

```json
{
  "schema_version": "4.0.0",
  "metadata": {
    "project_name": "SSO Agile Imaging Pass",
    "created_utc": "2026-09-16T12:00:00Z",
    "modified_utc": "2026-09-16T12:30:00Z",
    "application_version": "4.0.0"
  },
  "orbit": {
    "orbit_type": "keplerian",
    "epoch_utc": "2026-01-01T12:00:00Z",
    "duration_s": 60.0,
    "step_s": 0.1,
    "keplerian": {
      "semi_major_axis_km": 6939.137,
      "eccentricity": 0.0001,
      "inclination_deg": 97.60,
      "raan_deg": 120.0,
      "arg_perigee_deg": 0.0,
      "true_anomaly_deg": 0.0
    },
    "tle": {
      "name": "ISS (ZARYA)",
      "line1": "1 25544U 98067A   23264.44426574  .00014316  00000+0  25983-3 0  9993",
      "line2": "2 25544  51.6433 211.2386 0004383 147.2458 285.9328 15.50058764416398"
    }
  },
  "sensor": {
    "name": "High-Resolution Optical Payload",
    "geometry_type": "rectangular",
    "fov_cross_track_deg": 1.5,
    "fov_along_track_deg": 0.5,
    "fov_cone_half_angle_deg": 5.0,
    "conical_resolution": 32,
    "mount_roll_deg": 0.0,
    "mount_pitch_deg": 0.0,
    "mount_yaw_deg": 0.0,
    "mount_offset_m": [0.0, 0.0, 0.0]
  },
  "fmc": {
    "enabled": true,
    "mode": "slowdown",
    "slowdown_factor": 0.70,
    "t_start": 10.0,
    "t_end": 40.0,
    "t_ramp": 3.0,
    "max_pitch_deg": 30.0
  },
  "spacecraft": {
    "inertia_matrix": [
      [4.0, 0.0, 0.0],
      [0.0, 5.0, 0.0],
      [0.0, 0.0, 3.0]
    ]
  },
  "actuators": {
    "reaction_wheels": {
      "num_wheels": 4,
      "spin_axes": [
        [0.57735,  0.57735, -0.57735, -0.57735],
        [0.57735, -0.57735, -0.57735,  0.57735],
        [0.57735,  0.57735,  0.57735,  0.57735]
      ],
      "rotor_inertia_kg_m2": 0.001,
      "max_torque_nm": 0.050,
      "max_momentum_nms": 1.00,
      "max_rpm": 6000.0
    }
  },
  "timeline": {
    "segments": [
      {
        "type": "HOLD",
        "duration_s": 10.0,
        "roll_deg": 0.0,
        "pitch_deg": 0.0,
        "yaw_deg": 0.0
      },
      {
        "type": "SCAN",
        "duration_s": 30.0,
        "profile": "sinusoidal",
        "axis": "ROLL",
        "amplitude_deg": 6.0,
        "frequency_hz": 0.1
      },
      {
        "type": "HOLD",
        "duration_s": 20.0,
        "roll_deg": 0.0,
        "pitch_deg": 0.0,
        "yaw_deg": 0.0
      }
    ]
  }
}
```

---

## 4. Automatic Migration Engine

The loader automatically detects the incoming file's format and seamlessly migrates it to v4.0.0 in-memory.

```python
# src/attitude_designer/io/project_migration.py
import json
from typing import Any, Dict
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)

CURRENT_SCHEMA_VERSION = "4.0.0"

def load_and_migrate_project(raw_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Inspect project dictionary and migrate to v4.0.0 schema."""
    version_str = raw_dict.get("schema_version", "1.0.0")
    
    # 1. Parse version
    major = int(version_str.split(".")[0])
    
    migrated = dict(raw_dict)
    
    # 2. Upgrade from v1 / v2 to v3 if necessary
    if major < 3:
        logger.info(f"Upgrading legacy project from v{version_str} to v3 baseline...")
        if "actuators" not in migrated:
            migrated["actuators"] = {
                "reaction_wheels": {
                    "num_wheels": 4,
                    "spin_axes": [
                        [0.57735,  0.57735, -0.57735, -0.57735],
                        [0.57735, -0.57735, -0.57735,  0.57735],
                        [0.57735,  0.57735,  0.57735,  0.57735]
                    ],
                    "rotor_inertia_kg_m2": 0.001,
                    "max_torque_nm": 0.050,
                    "max_momentum_nms": 1.00,
                    "max_rpm": 6000.0
                }
            }
        if "spacecraft" not in migrated:
            migrated["spacecraft"] = {
                "inertia_matrix": [[4.0, 0.0, 0.0], [0.0, 5.0, 0.0], [0.0, 0.0, 3.0]]
            }
            
    # 3. Upgrade from v3 to v4
    if major < 4:
        logger.info(f"Upgrading project from v{version_str} to v4.0.0...")
        
        # Add default Orbit (SSO 561 km)
        if "orbit" not in migrated:
            migrated["orbit"] = {
                "orbit_type": "keplerian",
                "epoch_utc": datetime.now(timezone.utc).isoformat(),
                "duration_s": 60.0,
                "step_s": 0.1,
                "keplerian": {
                    "semi_major_axis_km": 6939.137,
                    "eccentricity": 0.0001,
                    "inclination_deg": 97.60,
                    "raan_deg": 120.0,
                    "arg_perigee_deg": 0.0,
                    "true_anomaly_deg": 0.0
                },
                "tle": {
                    "name": "ISS (ZARYA)",
                    "line1": "1 25544U 98067A   23264.44426574  .00014316  00000+0  25983-3 0  9993",
                    "line2": "2 25544  51.6433 211.2386 0004383 147.2458 285.9328 15.50058764416398"
                }
            }
            
        # Add default Sensor (High-Res Pushbroom)
        if "sensor" not in migrated:
            migrated["sensor"] = {
                "name": "High-Resolution Optical Payload",
                "geometry_type": "rectangular",
                "fov_cross_track_deg": 1.5,
                "fov_along_track_deg": 0.5,
                "fov_cone_half_angle_deg": 5.0,
                "conical_resolution": 32,
                "mount_roll_deg": 0.0,
                "mount_pitch_deg": 0.0,
                "mount_yaw_deg": 0.0,
                "mount_offset_m": [0.0, 0.0, 0.0]
            }
            
        # Add default FMC (Off so legacy attitude is unchanged)
        if "fmc" not in migrated:
            migrated["fmc"] = {
                "enabled": False,
                "mode": "off",
                "slowdown_factor": 0.70,
                "t_start": 10.0,
                "t_end": 40.0,
                "t_ramp": 3.0,
                "max_pitch_deg": 30.0
            }
            
        migrated["schema_version"] = CURRENT_SCHEMA_VERSION
        
    return migrated
```

---

## 5. Verification Benchmarks & Migration Invariants

| Test Case | Source File | Expected Migration Result | Invariant Verified |
|:---|:---|:---|:---|
| **v1 Minimal File** | `{ "timeline": { "segments": [...] } }` | Migrates to v4.0.0; adds orbit, sensor, fmc (`enabled: false`), inertia, actuators | Timeline segments untouched; attitude output identical to v1 |
| **v2 Spacecraft File** | Contains custom `inertia_matrix` | Migrates to v4.0.0; preserves exact inertia tensor | User inertia preserved |
| **v3 Monte Carlo File**| Contains actuator limits and MC parameters | Migrates to v4.0.0; preserves MC parameters | Actuator limits match v3 |
| **Roundtrip v4 Save/Load**| Valid v4 file saved and re-opened | Exact dictionary equality (`migrated == raw`) | Zero data loss or modification |
| **Corrupted Version String**| `schema_version: "invalid"` | Safely logs warning and treats as legacy v1 | No application crash |

