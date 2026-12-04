---
title: STK Attitude Designer Documentation & Technical Wiki
category: Overview
tags: [introduction, overview, wiki, architecture, stk]
summary: Comprehensive technical and user documentation for STK Attitude Designer v3.0, including kinematics, ADCS analysis, and STK export.
---

# STK Attitude Designer — Technical & User Wiki

Welcome to the technical wiki for **STK Attitude Designer v3.0**.

STK Attitude Designer is a desktop engineering application built for mission architects, spacecraft guidance and navigation engineers (GNC/AOCS/ADCS), and systems analysts. It provides an interactive environment to author complex spacecraft attitude profiles, verify kinematics, compute preliminary rigid-body torques and reaction wheel momentum budgets, perform payload usability and power trade studies, and export fully verified attitude ephemeris to Ansys Systems Tool Kit (STK 13).

```mermaid
graph LR
    subgraph Input ["1. Mission Design"]
        M[Maneuver Sequence]
        G[Geometry & Inertia]
        W[Actuators RW]
    end

    subgraph Core ["2. Computational Engines"]
        K[Kinematics & SO3 Engine]
        A[ADCS Deterministic Pipeline]
        V[Constraint Validation]
    end

    subgraph Output ["3. Results & Delivery"]
        P[Interactive 3D / Plots]
        S[Studies Opt / MC]
        E[STK 13 .a / CSV / JSON]
    end

    Input --> Core
    Core --> Output
```

---

## Wiki Structure & Learning Path

This wiki is partitioned into targeted modules designed for direct human reading, operational reference, and ingestion by automated retrieval systems (RAG / LLM agents):

### Part 1: Getting Started & Workspaces
* [01. Getting Started](01_getting_started.md) — Prerequisites, installation, environment setup, and a 5-minute initial tutorial.
* [02. Basic Analysis Mode](02_basic_analysis.md) — High-level kinematic design, sequential programming, and quick verification.
* [03. Advanced Analysis Mode](03_advanced_analysis.md) — Engineering ADCS fidelity, actuator dynamics, payload analysis, and power sizing.

### Part 2: Attitude Profile Synthesis & Kinematics
* [04. Attitude Programming & Timeline](04_attitude_programming.md) — Sequential vs. Legacy timeline logic, segment resolution, and execution strip.
* [05. Maneuvers Guide](05_maneuvers.md) — Hold, Slew, Scan, and Custom / Tabular profiles.
* [06. Profile Kinematics & S-Curves](06_profiles.md) — Analytical equations for Linear, Half-Cosine, Bang-Bang, Quintic, and S-Curve (jerk-limited) motions.

### Part 3: Spacecraft Physics & Subsystem Modeling
* [07. Spacecraft Model & Visualization](07_spacecraft_model.md) — 3D mesh rendering (.obj, .stl, .gltf), default CubeSat model, and coordinate alignment.
* [08. Mass, Geometry & Inertia](08_mass_geometry_inertia.md) — Analytical cuboid + solar array synthesis (Mode A) vs. direct 3x3 inertia tensor input (Mode B).
* [09. Reaction Wheels & Allocation](09_reaction_wheels.md) — Pyramid, orthogonal, and arbitrary wheel geometries, Moore-Penrose pseudo-inverse allocation, and nullspace redistribution.
* [10. Preliminary ADCS Analysis](10_adcs_analysis.md) — Euler rotational dynamics, disturbance torques (gravity gradient, magnetic dipole), and actuator integration.
* [11. Payload & Usability Analysis](11_payload_analysis.md) — Boresight pointing, off-nadir line of sight, settling time windows, and jitter proxy.
* [12. Power Proxy Analysis](12_power_proxy.md) — Solar array cosine illumination efficiency and simplified battery energy storage trade studies.

### Part 4: Design Studies & Optimization
* [13. Maneuver Optimization](13_optimization.md) — Golden-section search maximizing scan rates or minimizing slew durations under wheel torque limits.
* [14. Monte Carlo Uncertainty Analysis](14_monte_carlo.md) — Probabilistic perturbation of spacecraft inertia, wheel friction, and sensor noise.

### Part 5: User Interface & Scientific Tools
* [15. Interactive 3D Viewer](15_3d_viewer.md) — PyVistaQt rendering, coordinate trihedrons, boresight cone, wheel vectors, and ground grid.
* [16. Plots, Diagnostics & Playback](16_plots_and_results.md) — Matplotlib multi-channel telemetry, blitting performance, and time scrubbing.
* [17. Validation & State Machine](17_validation_and_state_machine.md) — `SolutionState` reactive pipeline, boundary continuity, and constraint violation severity.

### Part 6: Interoperability & Formats
* [18. STK 13 Attitude Export (.a)](18_stk_export.md) — Ansys STK attitude ephemeris standard, format specifications, quaternion normalization checks, and STK COM loading.
* [19. Project Files & Serialization](19_project_files.md) — `.attproj.json` schema, atomic write mechanisms, and regression reproducibility.

### Part 7: Developer, Verification & Theory Reference
* [20. Troubleshooting & Common Pitfalls](20_troubleshooting.md) — Diagnosis of kinematics singularities, actuator saturation, and rank loss.
* [21. Scientific Conventions & Math](21_scientific_conventions.md) — STK 3-2-1 Euler sequence, quaternion conventions, and $SO(3)$ Lie algebra logarithm for body rates.
* [22. System Architecture](22_architecture.md) — Layered decoupling (Domain, Engine, ADCS, Exporters, UI) and concurrency model.
* [23. Developer & Extension Guide](23_developer_guide.md) — Step-by-step instructions for adding custom maneuvers, kinematic profiles, and export formats.
* [24. Testing & Verification Suite](24_testing.md) — Pytest harness, analytical validation tests, GUI headless testing, and test coverage.
* [25. Comprehensive Glossary](25_glossary.md) — AOCS/ADCS acronyms, mathematical symbols, and engineering definitions.
* [26. Frequently Asked Questions (FAQ)](26_faq.md) — Answers to common modeling, validation, and export questions.

### Part 8: v4 Mission Geometry, Sensors & FMC
* [27. Orbit Propagation & Ephemeris](27_orbit_propagation.md) — SGP4 TLE propagation, two-body Keplerian fallback, and TEME-to-ECEF transformations.
* [28. Mission Geometry & WGS84](28_mission_geometry.md) — WGS84 oblate ellipsoid math, closed-form quadratic ray-ellipsoid intersection, and Bowring geodetics.
* [29. Optical Sensor Model](29_sensor_model.md) — Rectangular and conical FOV payload geometries, mounting rotations (Euler YPR), and boundary ray generation.
* [30. Ground Footprint & Swaths](30_ground_footprint.md) — Footprint polygon generation, swath width, along-track footprint length, and ground velocity metrics.
* [31. Forward Motion Compensation (FMC)](31_fmc.md) — Physical principles, Slowdown Factor ($s$), Ground Lock, quintic $C^2$ ramp smoothing, and vector pointing laws.
* [32. 2D Geographic Ground View](32_2d_ground_view.md) — Equirectangular ground track map, offline Natural Earth coastlines, and antimeridian ($\pm 180^\circ$) segment splitting.
* [33. 3D Mission Environment View](33_3d_mission_view.md) — Interactive PyVista space environment, WGS84 globe, dynamic sensor frustum, and standard camera presets.

---

## Core Technology Stack

| Component | Library / Framework | Role |
| :--- | :--- | :--- |
| **Language** | Python 3.11+ | Core implementation |
| **User Interface** | PySide6 (Qt 6.6+) | Desktop GUI, widgets, menus, styling |
| **Numerical Computing** | NumPy $\ge$ 1.26, SciPy $\ge$ 1.11 | Matrix algebra, ODE integration, $SO(3)$ kinematics |
| **3D Rendering** | PyVista $\ge$ 0.43, PyVistaQt, VTK 9.3+ | OpenGL hardware-accelerated spacecraft rendering |
| **Plotting** | Matplotlib $\ge$ 3.8 | Real-time multi-channel telemetry with blitting |
| **Persistence** | Native JSON + Atomic Replacement | Structured project serialization (`.attproj.json`) |
| **Documentation** | MkDocs + Material for MkDocs | Static HTML local wiki with live search |

