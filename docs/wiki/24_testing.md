---
title: 24. Verification & Testing Suite
category: Verification
tags: [testing, pytest, pytest-qt, analytical tests, regression, coverage]
summary: Testing harness architecture, analytical equation verification, headless Qt GUI testing, and regression suite execution.
---

# 24. Verification & Testing Suite

STK Attitude Designer is verified using a comprehensive automated test suite executed via `pytest`. The suite covers analytical kinematics, dynamics derivations, GUI events, file format exports, and regression benchmarks.

---

## 1. Running the Test Suite

To run the complete test suite:

```powershell
# Standard quiet test run with local temporary directories
pytest -q --basetemp=".\.pytest_tmp" -o "cache_dir=.\.pytest_tmp\.cache"

# Verbose execution with timing details
pytest -v --basetemp=".\.pytest_tmp" -o "cache_dir=.\.pytest_tmp\.cache"

# Target specific test modules
pytest tests/test_kinematics.py
pytest tests/test_adcs_v3.py
pytest tests/test_logger.py
```

Expected result: **428 passed, 2 skipped** in approximately one minute.

---

## 2. Test Architecture & Pytest Markers

The test suite is partitioned into specialized domains:

```mermaid
graph TD
    subgraph PureMath ["1. Analytical & Physical Math (Headless)"]
        T1[test_kinematics.py: SO3 rates, Euler sequences]
        T2[test_profiles.py: S-Curve, Quintic, Bang-Bang]
        T3[test_adcs.py: Reaction wheel allocation, Euler dynamics]
        T4[test_v3_audit_improvements.py: Mass & parallel axis theorem]
    end

    subgraph MissionV4 ["2. v4 Mission Geometry & FMC (tests/unit & integration)"]
        T5[test_wgs84_geometry.py: 10k-grid <1um Bowring, rays]
        T6[test_reference_frames.py: GMST82, TEME-ECEF, VVLH]
        T7[test_orbit_propagation.py: SGP4 Vanguard, Kepler]
        T8[test_sensor_footprint.py: Rect/conic FOV, swath]
        T9[test_fmc_solver.py: Slowdown, Ground Lock, SO3]
        T10[test_adcs_feasibility.py: Sizing, margins, s_max]
        T11[test_mission_pipeline.py: Unified solve_mission]
    end

    subgraph Interop ["3. Exporters & File Formats"]
        T12[test_io_export.py: .a header, quaternions norm error]
        T13[test_project_migration_v4.py: v1-v4 schema migrations]
        T16[test_stk_export_v4.py: programmed/final export modes]
        T17[test_external_csv_integrity.py: metadata warnings]
    end

    subgraph GUI ["4. Desktop UI Tests (pytest-qt)"]
        T14[test_gui.py: Signal wiring, tabs, state machine]
        T15[test_logger.py: Logging, UTF-8 preservation, menu action]
    end

    subgraph Acceptance ["5. v4 Acceptance Scenarios"]
        T18[tests/acceptance: nominal, FMC, Ground Lock, STK, migration]
    end
```

### Pytest Markers
* `@pytest.mark.gui`: Designates tests that instantiate Qt widgets. In CI/headless environments, Qt automatically runs with `QT_QPA_PLATFORM=offscreen`.
* `@pytest.mark.stk`: Optional integration tests that connect to a live local instance of Ansys STK 13 via the STK Python COM bridge. If STK is not installed, this test is gracefully skipped.

---

## 3. Key Analytical Verification Benchmarks

### 1. Mass & Inertia Estimation Test
`tests/test_v3_audit_improvements.py` verifies the exact analytical equation of the cuboid bus plus dual deployable solar array wings:
* Dry mass: $120.0\text{ kg}$, array mass fraction: $0.25$ ($m_{\text{bus}} = 90\text{ kg}, m_{\text{sa}} = 30\text{ kg}$).
* Bus dimensions: $0.8\text{ m} \times 0.8\text{ m} \times 1.2\text{ m}$.
* Solar array wing dimensions: $1.5\text{ m} \times 0.5\text{ m} \times 0.02\text{ m}$.
* Yoke length: $L_{\text{yoke}} = 0.06\text{ m}$.
* Verifies to within $10^{-6}\text{ kg}\cdot\text{m}^2$:
  $$I_{xx} \approx 13.805, \quad I_{yy} \approx 8.447, \quad I_{zz} \approx 15.065$$

### 2. Wheel Allocation Pseudo-Inverse Test
`tests/test_adcs_v3.py` evaluates a 4-wheel pyramid with cant angle $\beta = 54.74^\circ$:
* Checks that $\mathbf{W} \mathbf{W}^T = \frac{4}{3} \mathbf{I}_{3 \times 3}$.
* Verifies that applying a pure roll torque $\boldsymbol{\tau}_{\text{body}} = [0.1, 0, 0]^T$ allocates equal and opposite torques to wheels 1 and 2 with zero torque on wheels 3 and 4.

### 3. Quaternion Unit Norm Error Test
`tests/test_stk_export.py` generates 5,000 attitude points and asserts that:
$$\max_k \left| \|\mathbf{q}(t_k)\|_2 - 1.0 \right| < 10^{-12}$$
