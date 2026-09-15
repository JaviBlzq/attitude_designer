---
title: 23. Developer & Extension Guide
category: Development
tags: [developer, contributing, extensions, custom maneuver, api, ruff, code standards]
summary: Guide for extending STK Attitude Designer, adding new maneuver types, integrating custom kinematics profiles, and maintaining code standards.
---

# 23. Developer & Extension Guide

This guide assists software engineers and spacecraft researchers who wish to add new capabilities, implement custom maneuver types, or integrate new physical disturbance models into STK Attitude Designer.

---

## 1. Development Environment Setup

Clone the repository and install all development, visualization, and documentation tools:

```powershell
git clone <repo-url> AOCS
cd AOCS
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
pip install -e ".[dev,model,docs]"
```

### Code Formatting & Linting
The project enforces strict code style using **Ruff**:
```powershell
# Check for lint violations
ruff check src tests

# Automatically fix format and import order
ruff format src tests
```

---

## 2. Adding a New Maneuver Type

To add a new maneuver type (e.g., `SpinStabilizeManeuver`):

```mermaid
graph TD
    M1["1. Define Dataclass in domain/maneuvers.py"] --> M2["2. Implement Evaluator in engine/timeline.py"]
    M2 --> M3["3. Add Form Fields in ui/maneuver_editor.py"]
    M3 --> M4["4. Update Serializer in exporters/project_serializer.py"]
    M4 --> M5["5. Add Unit & Analytical Tests in tests/"]
```

### Step 1: Define Domain Model in `src/stk_attitude_designer/domain/maneuvers.py`
```python
@dataclass(slots=True)
class SpinStabilizeManeuver:
    name: str = "Spin Stabilization"
    start_time_s: float = 0.0
    duration_s: float = 60.0
    spin_axis: Axis = Axis.YAW
    spin_rate_deg_s: float = 10.0
    kind: str = "SpinStabilize"
```

### Step 2: Implement Trajectory Evaluation in `src/stk_attitude_designer/engine/timeline.py`
In `resolve_segment()`:
```python
if isinstance(maneuver, SpinStabilizeManeuver):
    t_local = t_eval - maneuver.start_time_s
    delta_angle = maneuver.spin_rate_deg_s * t_local
    # Map to Roll, Pitch, or Yaw array...
```

### Step 3: Add Form UI in `src/stk_attitude_designer/ui/maneuver_editor.py`
Create the editor fields and bind them in `load_maneuver()` and `apply_edits()`.

---

## 3. Adding a New Kinematic Profile

To add a custom smoothing profile:
1. Open `src/stk_attitude_designer/profiles/`.
2. Inherit from `BaseProfile` in `base.py`.
3. Implement the abstract methods:
   * `position(tau: float) -> float`
   * `velocity(tau: float) -> float`
   * `acceleration(tau: float) -> float`
   * `jerk(tau: float) -> float`
4. Register the profile in `ProfileKind` (`domain/maneuvers.py`) and wire it into the `profile_factory`.

---

## 4. Architectural Rules for Contributors

1. **Zero UI Imports in Solvers**: Never import `PySide6`, `matplotlib`, or `pyvista` inside `domain/`, `engine/`, or `adcs/`.
2. **Determinism**: Calculations must be strictly deterministic. If random numbers are generated (as in Monte Carlo), always expose an explicit `seed: int` parameter.
3. **Array Validation**: All numerical arrays returned in `AttitudeSolution` and `AdcsSolution` must pass `validate_arrays()`, ensuring no `NaN`, `Inf`, or mismatched lengths.

