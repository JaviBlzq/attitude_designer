---
title: 22. System Architecture & Threading
category: Architecture
tags: [architecture, design patterns, threading, qrunnable, thread pool, signals, modularity]
summary: Layered package architecture, decoupling of physics from UI, asynchronous calculation threading, and memory management.
---

# 22. System Architecture & Threading

STK Attitude Designer follows a strict decoupled, layered architecture where core physical and mathematical solvers have zero dependencies on Qt or the user interface.

---

## 1. Architectural Layers

```mermaid
graph TD
    subgraph LayerUI ["1. Presentation Layer (src/stk_attitude_designer/ui)"]
        MW[MainWindow]
        PP[PlotPanel]
        AV[AttitudeViewer]
        TLW[TimelineWidget]
        ADW[AdcsPanel]
    end

    subgraph LayerEngine ["2. Computation & ADCS Engines"]
        TL[engine/timeline.py]
        KIN[engine/kinematics.py]
        ADCS[adcs/analysis.py]
        PIPE[pipeline/mission_pipeline.py]
        ORBIT[orbit/]
        GEO[geometry/ + pointing/]
        ALLOC[adcs/allocation.py]
        OPT[adcs/optimization.py]
        MC[adcs/monte_carlo.py]
    end

    subgraph LayerDomain ["3. Pure Domain Models (src/stk_attitude_designer/domain)"]
        PROJ[Project & ProjectConfig]
        MAN[Hold, Slew, Scan Maneuvers]
        SOL[AttitudeSolution, AdcsSolution & MissionSolution]
    end

    subgraph LayerExporters ["4. Persistence & Exporters"]
        STKEXP[stk/writer.py]
        CSVEXP[exporters/csv_writer.py]
        JSONEXP[exporters/project_serializer.py]
    end

    LayerUI --> LayerEngine
    LayerUI --> LayerDomain
    LayerEngine --> LayerDomain
    LayerExporters --> LayerDomain
    PIPE --> ORBIT
    PIPE --> GEO
    PIPE --> ADCS
```

### Decoupling Rules
* **`domain/`**: Contains pure Python dataclasses and Enums (`Project`, `Maneuver`, `AttitudeSolution`). Does not import Qt, Matplotlib, or PyVista.
* **`engine/`, `orbit/`, `geometry/`, `pointing/` & `adcs/`**: Numerical routines implementing kinematics, propagation, WGS84 geometry, FMC, Euler dynamics, and allocation using NumPy and SciPy. They execute headlessly.
* **`pipeline/`**: The single scientific entry point. `solve_mission()` publishes one immutable, revision-tagged `MissionSolution` consumed by every GUI result view.
* **`ui/`**: PySide6 widgets present data, handle user events, and dispatch solver requests. Widgets do not call domain solvers independently.

---

## 2. Asynchronous Threading Model

To ensure 60 FPS UI responsiveness without freezing the interface during lengthy Monte Carlo sweeps or high-resolution simulations, all heavy calculations execute in background threads via Qt's `QThreadPool`:

```mermaid
sequenceDiagram
    actor User
    participant MW as MainWindow (GUI Thread)
    participant Debounce as QTimer (180ms)
    participant Pool as QThreadPool
    participant Worker as CalculationTask (Worker Thread)

    User->>MW: Modifies input parameter
    MW->>Debounce: restart()
    Note over Debounce: Prevents rapid-fire recalculations
    Debounce->>MW: timeout -> regenerate()
    MW->>MW: Clone project (deepcopy) & increment request_id
    MW->>Pool: start(CalculationTask)
    Note over Worker: Runs solve_mission(project snapshot, context)
    Worker->>MW: signals.complete.emit(request_id, MissionSolution)
    MW->>MW: Check request_id and revision via belongs_to()
    MW->>MW: Update map, 3D viewer, plots, timeline and summary
```

### Concurrency Guarantees
1. **Debounce Throttling**: A 180 ms single-shot timer (`self.debounce`) collates rapid spinbox keystrokes, ensuring only one background calculation executes per parameter adjustment.
2. **Revision Identification**: Each background task carries a monotonic `request_id`. If a user edits an input while a previous calculation is still running, the returning callback detects `request_id != self._request_id` and cleanly discards the obsolete result.
3. **Safe Teardown on Close**: In `closeEvent()`, the application stops the debounce timer, invalidates pending IDs, and invokes `self.pool.waitForDone(250)` to ensure all background threads drain safely without crashing into destroyed widgets.

---

## 3. Persistent Logging Architecture

Logging is managed centrally via `src/stk_attitude_designer/logger.py`:
* **Rotating File Handler**: Writes to `logs/stk_attitude_designer.log` with a 5 MB maximum size and 2 backup generations (`.log.1`, `.log.2`).
* **Encoding**: Strict UTF-8 preservation for scientific symbols ($\boldsymbol{\tau}, \boldsymbol{\Omega}, \Delta\theta$).
* **Safe Filesystem Fallback**: If the workspace `logs/` directory is read-only, logging automatically falls back to `~/.stk_attitude_designer/logs/` or the operating system temporary directory.
