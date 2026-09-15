---
title: 17. Validation Engine & Solution State Machine
category: Architecture
tags: [validation, state machine, solution state, constraints, severity, status badge]
summary: The reactive lifecycle state machine, validation rules, severity classification, and status badge indicators.
---

# 17. Validation Engine & Solution State Machine

To prevent invalid, unphysical, or out-of-date attitude profiles from being exported to flight systems or STK, STK Attitude Designer implements a strict **Solution State Machine** coupled with an automated validation engine.

---

## 1. Solution State Lifecycle

The application solution state is governed by the `SolutionState` enumeration:

```mermaid
stateDiagram-v2
    [*] --> NO_SOLUTION
    NO_SOLUTION --> CALCULATING: User edits input or loads project
    CALCULATING --> CURRENT: Calculation succeeds & matches revision
    CALCULATING --> ERROR: Calculation fails or input is invalid
    CURRENT --> STALE: User modifies input parameter
    STALE --> CALCULATING: Debounce timer expires (180ms)
    CURRENT --> ERROR: Infeasible constraint detected
    ERROR --> CALCULATING: User fixes invalid input
```

### State Definitions
* **`NO_SOLUTION`**: Application has initialized, but no solution has yet been computed.
* **`CALCULATING`**: A background worker thread is actively integrating kinematics and ADCS dynamics. The status badge displays *"Recalculating…"*.
* **`CURRENT`**: The currently rendered solution is mathematically valid and matches the exact active revision of the UI inputs.
* **`STALE`**: A UI parameter (such as duration or mass) has been changed, but the debounced calculation has not completed yet. Previous curves are dimmed to indicate they do not reflect current inputs.
* **`ERROR`**: The input contains an unphysical request (such as negative duration or $C^0$ attitude discontinuity) or the solver encountered an error.

---

## 2. Constraint Violation Severity Levels

Validation events are classified into three severity levels defined by the `Severity` enumeration:

| Severity | Color Code | Behavior | Export Permitted? |
| :--- | :--- | :--- | :--- |
| **`INFO`** | Cyan / Blue | Informational events (e.g., maneuver start/end, scan turnaround points). | **Yes** |
| **`WARNING`** | Amber / Orange | Physical warnings (e.g., ideal velocity steps, minor wheel torque saturation $< 5\%$). | **Yes** (with notice) |
| **`ERROR`** | Red | Fatal violations (e.g., quaternion discontinuity, NaN values, underactuated rank $< 3$). | **No** (Export Blocked) |

---

## 3. The Status Badge & Diagnostic Dialog

Located on the bottom control bar, the interactive **Status Badge** reflects the health of the current solution:

```mermaid
graph LR
    subgraph Badges ["Status Badge Visuals"]
        B1["✓ ALL CONSTRAINTS VALID (Green)"]
        B2["⚠ 2 Warning(s) (Amber)"]
        B3["✕ 1 Violation(s), 0 Warning(s) (Red)"]
    end
```

### Clicking the Status Badge
Clicking the status badge opens the **Validation Details Dialog**, which presents:
* Chronological listing of all constraint violations and engineering events.
* Exact mission timestamp ($t$) where each violation begins and ends.
* Root cause explanation and numerical margin (e.g., *Required wheel torque 0.245 N·m exceeds limit 0.200 N·m on RW2*).

---

## 4. Export Gating

Export actions (**STK .a Export**, **CSV Export**, **ADCS Export**) are strictly gated by the method:
```python
self._is_current_solution(require_adcs=False)
```
This check verifies that:
1. `solution_state == SolutionState.CURRENT`.
2. All UI inputs are valid without uncommitted edits.
3. Solution revision matches project revision (`_solution_revision == _project_revision`).
4. Zero violations of severity `ERROR` are present in the solution.
5. All numpy arrays pass strict finite-value checks (`np.all(np.isfinite(data))`).
If any check fails, export buttons are disabled, preventing corrupt files from escaping the application.

