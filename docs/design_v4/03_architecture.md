# STK Attitude Designer v4.0 — Software Architecture & Pipeline Design

**Document ID**: `DES-V4-03`  
**Status**: Approved Specification  
**Target Release**: v4.0.0  

---

## 1. Primary Architectural Principle: Decoupled Domains

To prevent architectural degradation as orbital mechanics and Earth geometry are added to the existing ADCS and kinematics tool, the software strictly enforces a **seven-domain decoupled separation of concerns**:

```mermaid
graph TD
    subgraph D1 ["1. Orbit Domain"]
        OP[OrbitPropagator: SGP4 / Keplerian]
        OS[OrbitStateSeries: r_teme, v_teme, r_ecef, v_ecef]
    end

    subgraph D2 ["2. Reference Frame Domain"]
        RF[OrbitalReferenceFrame: VVLH / Local Orbit Triad]
    end

    subgraph D3 ["3. Pointing Law & Attitude Domain"]
        PL[PointingLaw: Programmed / FMC]
        AP[Attitude Program: Hold / Slew / Scan]
        AS[AttitudeSolution: R_final, q, p, q, r, alpha]
    end

    subgraph D4 ["4. Sensor Domain"]
        SD[SensorDefinition: FOV, Boresight, Offsets]
        SR[Sensor Ray Generation in Body / Ref Frames]
    end

    subgraph D5 ["5. Ground Geometry Domain"]
        WGS[WGS84 Ellipsoid Ray Intersection]
        FP[FootprintSeries: Polygons, Centroid, Ground Track]
        GM[Ground Motion / Velocity Derivation]
    end

    subgraph D6 ["6. ADCS & Actuator Domain"]
        RBD[Rigid-Body Dynamics: Euler Inverse Torque]
        RWA[Reaction Wheel Allocation: W^+]
        ACT[Wheel Dynamics: Torques, Momentum, Speeds, Margins]
    end

    subgraph D7 ["7. Visualization & Presentation Domain"]
        V3D[3D Mission View: Earth, Orbit, Spacecraft, Frustum]
        M2D[2D Geographic Map: Ground Track, Footprints, AOI]
        PLT[Multi-Channel Telemetry Plots]
        UI[PySide6 UI Orchestration]
    end

    D1 --> D2
    D2 --> D3
    D3 --> D4
    D4 --> D5
    D3 --> D6
    D1 --> D7
    D3 --> D7
    D5 --> D7
    D6 --> D7
```

Each domain resides in its own isolated Python package under `src/stk_attitude_designer/` and communicates strictly through typed, immutable dataclasses. No physics or geometry class may import Qt, Matplotlib, or PyVista.

---

## 2. Solving Pipeline & Circularity Resolution

A fundamental design challenge in Forward Motion Compensation (FMC) is avoiding circular dependency:
* Footprint motion depends on satellite attitude.
* FMC attitude correction depends on desired footprint motion.
* ADCS feasibility depends on the final combined attitude rate.

STK Attitude Designer resolves this with a **deterministic feed-forward evaluation sequence**:

```mermaid
sequenceDiagram
    autonumber
    participant Orbit as 1. Orbit Engine
    participant Frame as 2. Frame Engine
    participant NomAtt as 3. Base/Programmed Attitude
    participant NomGeom as 4. Nominal Ground Intercept
    participant FMC as 5. FMC Pointing Law
    participant FinalAtt as 6. Attitude Composition
    participant ActualGeom as 7. Actual Footprint & Residuals
    participant ADCS as 8. ADCS & Wheel Allocation

    Orbit->>Frame: Propagate r(t), v(t) -> Generate VVLH Frame R_vvlh(t)
    NomAtt->>NomGeom: Evaluate Base + Scan Attitude R_nom(t)
    NomGeom->>FMC: Intersect nominal boresight with WGS84 -> p_nom(t), v_nom(t)
    FMC->>FinalAtt: Compute desired ground position p_des(t) -> Derive delta R_fmc(t)
    FinalAtt->>ActualGeom: Compose R_final(t) = R_vvlh * R_nom * R_fmc
    FinalAtt->>ADCS: Extract exact body rates omega(t), alpha(t) via SO(3) matrix log
    ActualGeom->>ActualGeom: Recompute actual corner rays, footprint area, achieved ground speed
    ActualGeom->>ADCS: Compute ground speed residual |v_achieved - v_desired|
    ADCS->>ADCS: Compute rigid-body torque, allocate to wheels, check margins
```

### Explanation of Solve Steps
1. **Step 1 (Orbit)**: The satellite position and velocity vectors are propagated in TEME and transformed to ECEF for all simulation timestamps $t \in [0, T_{\text{sim}}]$.
2. **Step 2 (Local Frame)**: The instantaneous VVLH local orbital reference frame $\mathbf{R}_{\text{vvlh\_to\_ecef}}(t)$ is established from $(\mathbf{r}_{\text{ecef}}, \mathbf{v}_{\text{ecef}})$.
3. **Step 3 & 4 (Nominal Geometry)**: The user's programmed attitude (e.g. Roll pendulum scan $\pm 6^\circ$) is evaluated without FMC. Its sensor boresight is intersected with WGS84 to produce the **nominal ground intercept track** $\mathbf{p}_{\text{nom}}(t)$ and nominal ground velocity $\mathbf{v}_{\text{nom}}(t)$.
4. **Step 5 (FMC Pointing Law)**: The desired ground intercept position is evaluated:
   $$\mathbf{p}_{\text{des}}(t) = \mathbf{p}_{\text{nom}}\left(t_0 + (1 - s)(t - t_0)\right)$$
   Where $s \in [0, 1]$ is the slowdown factor ($s=1.0$ for Ground Lock). The required line-of-sight unit vector $\hat{\mathbf{u}}_{\text{los}}(t) = \frac{\mathbf{p}_{\text{des}}(t) - \mathbf{r}_{\text{sat}}(t)}{\|\mathbf{p}_{\text{des}}(t) - \mathbf{r}_{\text{sat}}(t)\|}$ defines the FMC attitude correction rotation $\mathbf{R}_{\text{fmc}}(t)$.
5. **Step 6 (Attitude Composition)**: The final spacecraft orientation is composed via active rotation multiplication:
   $$\mathbf{R}_{\text{final}}(t) = \mathbf{R}_{\text{vvlh}}(t) \cdot \mathbf{R}_{\text{prog}}(t) \cdot \mathbf{R}_{\text{fmc}}(t)$$
6. **Step 7 (Actual Footprint)**: All sensor FOV corner rays are re-traced through the final orientation onto WGS84, computing exact footprint polygons, area, swath, and achieved ground speed.
7. **Step 8 (ADCS Feasibility)**: The exact body rates $(p, q, r)$ and accelerations $(\dot{p}, \dot{q}, \dot{r})$ are computed from $\mathbf{R}_{\text{final}}(t)$ using the validated $SO(3)$ Lie algebra matrix logarithm and fed into reaction wheel allocation to compute torque, momentum, and speed margins.

---

## 3. Modular Package Organization

The repository layout expands modularly without altering existing v3 modules:

```text
src/stk_attitude_designer/
├── __init__.py
├── app.py
├── logger.py
├── main.py
├── domain/                      <-- Pure domain models (Existing + v4 additions)
│   ├── maneuvers.py
│   ├── project.py
│   ├── solution.py
│   ├── orbit.py                 [NEW v4] OrbitDefinition, TLE, Keplerian
│   ├── sensor.py                [NEW v4] SensorDefinition, FOV geometry
│   ├── fmc.py                   [NEW v4] FMCConfig, FMCMode
│   └── mission_solution.py      [NEW v4] MissionGeometrySolution
├── orbit/                       <-- Orbit propagation & time engine [NEW v4]
│   ├── __init__.py
│   ├── base.py                  # OrbitPropagator ABC
│   ├── sgp4_propagator.py       # SGP4 / TLE wrapper via sgp4 package
│   ├── keplerian_propagator.py  # Two-body analytical Keplerian propagator
│   ├── time_utils.py            # UTC, Julian Dates, and GMST transforms
│   └── frames.py                # TEME, ECEF, VVLH coordinate frame transforms
├── geometry/                    <-- WGS84 & Sensor Geometry engine [NEW v4]
│   ├── __init__.py
│   ├── wgs84.py                 # Ellipsoid constants, ray-intersection, Bowring
│   ├── sensor_footprint.py      # FOV corner rays, intersection, area, swath
│   ├── ground_track.py          # Subsatellite point track derivation
│   └── aoi.py                   # Area of Interest intersection & coverage
├── pointing/                    <-- Pointing laws & FMC solver [NEW v4]
│   ├── __init__.py
│   ├── base.py                  # PointingLaw ABC
│   ├── programmed_law.py        # Classical programmed attitude wrapper
│   ├── fmc_law.py               # Forward Motion Compensation pointing law
│   └── composer.py              # Multi-rotation composition & rate extraction
├── engine/                      <-- Existing kinematics & timeline engine
│   ├── kinematics.py
│   ├── rotations.py
│   ├── timeline.py
│   └── validation.py
├── adcs/                        <-- Existing ADCS physics & actuators
│   ├── allocation.py
│   ├── analysis.py
│   ├── disturbance.py
│   ├── monte_carlo.py
│   ├── optimization.py
│   ├── rigid_body.py
│   └── wheel_dynamics.py
├── ui/                          <-- Desktop Presentation layer
│   ├── main_window.py           # Orchestration
│   ├── orbit_panel.py           [NEW v4] Orbit & TLE input widget
│   ├── sensor_panel.py          [NEW v4] Sensor configuration widget
│   ├── fmc_panel.py             [NEW v4] FMC controls & feasibility display
│   ├── ground_map_widget.py     [NEW v4] 2D Matplotlib geographic ground map
│   ├── mission_view_widget.py   [NEW v4] 3D PyVista Earth globe & orbit view
│   ├── plot_panel.py            # Telemetry curves
│   └── ...                      # Existing panels preserved
└── exporters/                   <-- Serialization & Interoperability
    ├── project_serializer.py    # .attproj.json v4.0 schema persistence
    ├── csv_writer.py
    └── adcs_writer.py
```

---

## 4. Asynchronous Concurrency Model

Calculating 57,000 orbit samples and ray-ellipsoid intersections at 10 Hz over a full orbit must never block the GUI thread.
* **`MissionCalculationTask(QRunnable)`**: Wraps the complete pipeline (Orbit $\to$ Frame $\to$ FMC $\to$ Geometry $\to$ ADCS).
* **Debounced Trigger**: Parameter changes restart a 180 ms single-shot debounce timer.
* **Request ID Invalidation**: Every calculation carries an incrementing `request_id`. Outdated results returning from the worker thread are cleanly discarded.
* **Safe Drain on Close**: Application teardown invokes `QThreadPool.waitForDone(250)` to drain running tasks without widget lifetime violations.

