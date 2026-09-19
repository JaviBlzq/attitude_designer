---
title: 19. Project Files & Serialization Schema
category: Interoperability
tags: [project file, json, serialization, schema, persistence, atomic]
summary: Structure and schema of the .attproj.json persistence format, atomic file writing mechanisms, and backward compatibility rules.
---

# 19. Project Files & Serialization Schema

STK Attitude Designer stores complete mission definitions, maneuvers, physical properties, reaction wheel clusters, and study configurations in human-readable, versioned JSON files (`.attproj.json`).

---

## 1. File Structure Overview

A project file encapsulates all domain dataclasses in a structured hierarchy:

```json
{
  "version": "3.0",
  "config": {
    "project_name": "Earth_Observation_Pendulum",
    "duration_s": 300.0,
    "calculation_dt_s": 0.1,
    "preview_fps": 30,
    "epoch_str": "2026-09-01T12:00:00.000000Z",
    "boresight_axis": [0.0, 0.0, 1.0]
  },
  "program_mode": "Sequential",
  "limits": {
    "max_body_rate_deg_s": {"value": 3.0, "enabled": true},
    "max_body_accel_deg_s2": {"value": 1.0, "enabled": true},
    "max_body_jerk_deg_s3": {"value": 0.5, "enabled": false}
  },
  "maneuvers": [
    {
      "kind": "Hold",
      "name": "Initial Nadir Stare",
      "duration_s": 60.0,
      "roll_deg": 0.0,
      "pitch_deg": 0.0,
      "yaw_deg": 0.0,
      "source": "Manual"
    },
    {
      "kind": "Scan",
      "name": "Cross-Track Roll Sweep",
      "axis": "Roll",
      "duration_s": 120.0,
      "min_angle_deg": -25.0,
      "max_angle_deg": 25.0,
      "period_s": 60.0,
      "repeat_mode": "Cycles",
      "profile": "S-Curve"
    }
  ],
  "adcs": {
    "fidelity": "Preliminary ADCS",
    "mass_kg": 120.0,
    "geometry": {
      "bus_x_m": 0.8,
      "bus_y_m": 0.8,
      "bus_z_m": 1.2,
      "solar_array_length_m": 1.5,
      "solar_array_width_m": 0.5,
      "solar_array_thickness_m": 0.02,
      "solar_array_mass_fraction": 0.25
    },
    "inertia": {
      "mode": "Analytical Geometry",
      "manual_matrix": [[15.0, 0.0, 0.0], [0.0, 12.0, 0.0], [0.0, 0.0, 18.0]]
    },
    "wheels": [
      {
        "name": "RW1",
        "axis": [0.57735, 0.57735, 0.57735],
        "max_torque_Nm": 0.2,
        "max_momentum_Nms": 4.0,
        "max_speed_rpm": 6000.0,
        "enabled": true
      }
    ]
  }
}
```

---

## 2. Atomic Persistence Architecture

To guarantee that a crash, power outage, or disk-full event never corrupts an existing project file, saving implements an **atomic replacement pattern** (`save_project` in `project_serializer.py`):

```mermaid
sequenceDiagram
    participant UI as Save Action
    participant Temp as Temp File (.tmp)
    participant Disk as Final .attproj.json

    UI->>Temp: Serialize JSON to temporary file in same directory
    UI->>Temp: flush() and os.fsync() to force disk sync
    UI->>Disk: os.replace(temp_path, target_path) [Atomic OS Operation]
    Note over Disk: Project updated atomically with zero corruption risk
```

1. Data is written to a temporary file in the target directory using `tempfile.NamedTemporaryFile`.
2. `os.fsync()` forces the operating system filesystem cache to flush to physical media.
3. `os.replace()` atomically renames the temporary file over the target destination.
4. If an exception occurs at any point, the original file remains unmodified.

---

## 3. Schema Evolution & Versioning

* Project files carry an integer envelope `"version": 4` and semantic `"schema_version": "4.0.0"` header (`domain/project_migration.py`).
* When loading older v1.0, v2.0, or v3.0 files, the migration engine (`migrate_project_dict`) performs automatic deterministic migration:
  * Missing fields (such as `fidelity`, `geometry`, or `wheels`) are populated with validated defaults.
  * For v4, `mission_geometry = {"enabled": False}` is explicitly set on legacy projects so they never execute unrequested orbit/FMC propagation or acquire synthetic geometry (Decision P6-02).
  * Legacy absolute maneuvers are preserved under `ProgramMode.ABSOLUTE`.
  * New v4 blocks include `orbit` (TLE or Keplerian elements), `sensor` (rectangular or conical FOV and mounting offsets), `fmc` (mode, slowdown, dwell window, quintic ramp), and reaction wheel pyramid cant angles.

### External Custom CSV integrity

When a project is saved, every referenced Custom CSV records its byte length and
nanosecond modification timestamp. Loading compares those values with the current
file. A changed or missing dependency produces an amber warning, leaves export
disabled, and requires an explicit recalculation.

This v4.0 safeguard is a metadata warning, not a content hash: project files are
not fully self-contained and copied files can preserve metadata. Content hashing
is planned for v4.1; optional embedded input data remains a later portability
feature.
