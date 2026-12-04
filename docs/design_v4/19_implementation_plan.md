# 19 — Phased Implementation Roadmap for Codex

## 1. Implementation Strategy

To ensure seamless execution, zero regressions, and maximum software quality, the implementation of `STK Attitude Designer v4.0` is structured into **8 sequential phases**. Each phase contains explicit file deliverables, functional objectives, and completion verification tests.

```
Phase 1: Math Foundations (WGS84 & Frames)
   │
Phase 2: Orbit Propagation (SGP4 & Keplerian)
   │
Phase 3: Sensor Optics & Ground Footprint
   │
Phase 4: FMC Pointing Solver & Lie Kinematics
   │
Phase 5: ADCS Feasibility & Margin Optimization
   │
Phase 6: Data Models & Unified Mission Pipeline
   │
Phase 7: GUI Panels, 2D Basemap & 3D Frustum
   │
Phase 8: Full Acceptance Verification (All Scenarios)
```

---

## 2. Detailed Phase Breakdown

### Phase 1: Mathematical Foundations & Coordinate Frames
- **Deliverables**:
  - `src/attitude_designer/geometry/wgs84.py`: Ellipsoid constants, quadratic ray intersection, Bowring geodetics.
  - `src/attitude_designer/geometry/frames.py`: GMST, TEME $\to$ ECEF, VVLH frame builder.
  - `tests/unit/test_wgs84_geometry.py`
  - `tests/unit/test_reference_frames.py`
- **Verification Gate**:
  - All Bowring roundtrips $< 1\text{ \mu m}$.
  - Analytical nadir and polar ray intersections match exact surface coordinates.
  - All VVLH frames orthonormal with $\det(\mathbf{R}) = 1.0$.

### Phase 2: Orbit Propagation Engine
- **Deliverables**:
  - Add `sgp4>=2.20` to `pyproject.toml` / `requirements.txt`.
  - `src/attitude_designer/orbit/base.py`: `OrbitPropagator` ABC.
  - `src/attitude_designer/orbit/sgp4_propagator.py`: SGP4 implementation with TEME $\to$ ECEF.
  - `src/attitude_designer/orbit/keplerian_propagator.py`: Two-body Keplerian with Newton-Raphson.
  - `src/attitude_designer/orbit/presets.py`: SSO 561 km, ISS, Starlink, Molniya, GEO.
  - `tests/unit/test_orbit_propagation.py`
- **Verification Gate**:
  - SGP4 ISS test matches Vallado AIAA 2006-6753 benchmark $< 10\text{ mm}$.
  - Two-body energy conservation $< 10^{-12}$.

### Phase 3: Sensor Optics & Ground Footprint Model
- **Deliverables**:
  - `src/attitude_designer/sensor/model.py`: `SensorDefinition`, boundary rays (rectangular & conical), mounting transforms.
  - `src/attitude_designer/sensor/footprint.py`: Surface polygon generation, swath width, along-track length, limb clipping.
  - `src/attitude_designer/sensor/presets.py`: Pushbroom, multispectral, framing presets.
  - `tests/unit/test_sensor_model.py`
- **Verification Gate**:
  - Rectangular pushbroom at $561\text{ km}$ yields swath width $14.69 \pm 0.1\text{ km}$.
  - Boundary rays maintain unit length; conical perimeter is symmetric.

### Phase 4: FMC Vector Solver & Lie Algebra Kinematics
- **Deliverables**:
  - `src/attitude_designer/fmc/solver.py`: Quintic ramp, retarded ground curve interpolation, LOS vector solve, attitude composition $\mathbf{R}_{\text{final}} = \mathbf{R}_{\text{fmc}} \mathbf{R}_{\text{prog}}$.
  - `src/attitude_designer/fmc/kinematics.py`: $SO(3)$ Lie algebra matrix logarithm angular rate and acceleration extraction.
  - `tests/unit/test_fmc_solver.py`
- **Verification Gate**:
  - FMC $s = 0.70$ reduces along-track ground velocity by exactly $70\% \pm 1\%$.
  - FMC $s = 1.0$ holds boresight ground intercept stationary $< 10\text{ cm}$ over $30\text{ s}$.
  - Composed attitude preserves cross-track roll scan amplitude ($\pm 6.0^\circ$).

### Phase 5: ADCS Feasibility & Actuator Allocation
- **Deliverables**:
  - `src/attitude_designer/adcs/feasibility.py`: Upgrade existing actuator solver to support composed kinematics, non-linear Euler equations, 4-wheel pyramid allocation, momentum integration, margins.
  - `src/attitude_designer/adcs/optimizer.py`: 1D bisection solver for maximum feasible slowdown factor $s_{\max}$.
  - `tests/unit/test_adcs_feasibility.py`
- **Verification Gate**:
  - Pyramid allocation satisfies $\mathbf{A}\boldsymbol{\tau}_w = -\mathbf{T}_{\text{req}}$.
  - Wheel momentum integration matches angular impulse.
  - Bisection correctly identifies saturation boundary.

### Phase 6: Data Models & Unified Mission Pipeline
- **Deliverables**:
  - `src/attitude_designer/models/config.py`: Strong dataclasses for input configurations.
  - `src/attitude_designer/models/solution.py`: Unified solution containers.
  - `src/attitude_designer/pipeline/mission_pipeline.py`: Pure non-circular orchestrator executing: Orbit $\to$ Attitude $\to$ Sensor $\to$ FMC $\to$ Kinematics $\to$ ADCS $\to$ Telemetry.
  - `src/attitude_designer/io/project_migration.py`: v4.0.0 schema migration engine.
  - `tests/unit/test_project_migration.py`
  - `tests/integration/test_mission_pipeline.py`
- **Verification Gate**:
  - End-to-end mission pipeline executes cleanly in $< 200\text{ ms}$.
  - Legacy v1, v2, v3 project files migrate without data loss.

### Phase 7: GUI Panels, 2D Basemap & 3D Frustum
- **Deliverables**:
  - `src/attitude_designer/gui/widgets/orbit_panel.py`: Orbit configuration, TLE validator, presets.
  - `src/attitude_designer/gui/widgets/sensor_panel.py`: FOV inputs, presets, mounting offsets.
  - `src/attitude_designer/gui/widgets/fmc_panel.py`: Mode toggle, slowdown slider, $s_{\max}$ button, feasibility badge.
  - `src/attitude_designer/gui/widgets/map_2d_widget.py`: Matplotlib canvas with offline Natural Earth coastlines, dateline split logic.
  - `src/attitude_designer/gui/resources/basemap/coastlines_110m.npz`: Packaged vector coastlines.
  - `src/attitude_designer/gui/views/view_3d.py`: PyVista WGS84 globe, 3D orbit polyline, translucent optical frustum, surface footprint.
  - `src/attitude_designer/gui/controllers/playback_controller.py`: Synchronized clock driving 3D, 2D, and plot scrubbers.
  - `tests/gui/test_gui_integration.py`
- **Verification Gate**:
  - 2D map renders smoothly with zero dateline streaks.
  - 3D frustum projects correctly onto curved WGS84 globe.
  - Interactive playback runs at 60 FPS without memory leaks.

### Phase 8: Full Acceptance Verification & Documentation
- **Deliverables**:
  - Execute full regression suite: `pytest tests/` (184 original + new tests).
  - Execute 5 Acceptance Scenarios from Doc 18.
  - Update user wiki in `docs/wiki/`.
- **Verification Gate**:
  - 100% passing tests.
  - Certification of v4.0.0 release.

