# 31 — Performance Budget
**Document ID**: DES-V4-31
**Status**: Pre-Phase 8 Systems Review
**Branch**: feature/v4-mission-geometry
**Baseline**: d11a3dc (Phase 6 complete) — 390 passed, 2 skipped

> [!IMPORTANT]
> This document defines performance TARGETS. No optimization work is performed.

## Performance Categories and Budgets

### 1. Scientific Mission Solve
| Operation | Target | Notes |
|:---|:---|:---|
| `solve_mission()` full pipeline | < 200 ms | 601 samples (60s at 10 Hz). Phase 6 spec requirement. |
| Programmed attitude evaluation | < 20 ms | Timeline stitching + profile evaluation |
| Orbit propagation (Kepler) | < 10 ms | Analytical two-body, 601 samples |
| Orbit propagation (SGP4) | < 50 ms | Numerical mean-element, 601 samples |
| Sensor footprint series | < 30 ms | 601 ray-ellipsoid intersections × 4 corners |
| FMC solve | < 30 ms | Retarded timeline + SO(3) composition |
| ADCS feasibility | < 30 ms | Euler dynamics + allocation + integration |
| Total pipeline | < 200 ms | Sum of above with overhead |

### 2. s_max Trade Study
| Operation | Target | Notes |
|:---|:---|:---|
| Single s evaluation | < 200 ms | One full solve_mission() call |
| Grid search (≤128 evals) | < 25 s | Acceptable for background worker |
| Bisection (≤12 evals) | < 2.5 s | Fast convergence path |
| User-facing constraint | BACKGROUND ONLY | Never blocks UI thread |

### 3. GUI Update
| Operation | Target | Notes |
|:---|:---|:---|
| Parameter edit debounce | 180 ms | Single-shot QTimer |
| Result display update | < 50 ms | After solve_mission() completes |
| State machine transition | < 5 ms | CURRENT → STALE → CALCULATING |
| Panel widget update | < 16 ms | Individual panel refresh |
| Mode switch (Basic↔Advanced) | < 100 ms | Widget show/hide only |

### 4. 2D Map Refresh (Phase 7 Target)
| Operation | Target | Notes |
|:---|:---|:---|
| Initial map render (coastlines) | < 500 ms | One-time on first display |
| Ground track update | < 16 ms (60 FPS) | Polyline update only |
| Footprint polygon update | < 16 ms | Single polygon, no accumulation |
| Swath corridor trail | < 33 ms (30 FPS) | PolyCollection batch update |
| Fit orbit / fit footprint | < 100 ms | Axes rescaling only |
| Map must NOT trigger solve | 0 ms compute | Pan/zoom are pure view operations |

### 5. 3D Playback (Phase 7 Target)
| Operation | Target | Notes |
|:---|:---|:---|
| 3D frame update (scrubbing) | < 8 ms (60 FPS target) | actor.SetUserMatrix() + frustum vertex update |
| 3D initial scene setup | < 2 s | Earth globe + orbit polyline + satellite actor |
| Camera preset switch | < 50 ms | View transform only |
| Layer toggle | < 5 ms | Visibility flag only |
| 3D must NOT trigger solve | 0 ms compute | Camera motion is pure view |

### 6. Scrubbing / Playback
| Operation | Target | Notes |
|:---|:---|:---|
| Time cursor update (all views) | < 16 ms total | Synchronized 2D + 3D + plots |
| Playback 1x speed | 30-60 FPS | QTimer-driven |
| Playback 100x speed | ≥30 FPS | Frame skipping allowed |
| No memory leak over 10 min | 0 MB growth | Actor/artist reuse required |

### 7. Project I/O
| Operation | Target | Notes |
|:---|:---|:---|
| Project save | < 50 ms | JSON serialization + atomic write |
| Project load | < 50 ms | JSON parse + migration |
| STK .a export | < 100 ms | 601 quaternion rows |
| ADCS CSV export | < 50 ms | Column formatting |

## Architectural Rules

1. **Science never runs on GUI thread**: All `solve_mission()` calls use `QRunnable` worker.
2. **Camera motion never triggers solve**: Pan, zoom, rotate, scrub are pure view operations.
3. **s_max is never automatic**: Runs only on explicit user request.
4. **Map/3D redraw only on mission result**: Geometry updates come from MissionSolution, not from live computation.
5. **Debounce protects solve**: 180ms timer prevents rapid-fire recalculations during slider drags.

## Current Measured Performance

- Full pipeline solve (Phase 6 integration test): Observed within spec (test suite completes 390 tests in ~49s, including many solve_mission() calls).
- Individual test timing not benchmarked at this stage.

> [!NOTE]
> Performance optimization is explicitly out of scope for this document. These budgets will be validated after Phase 7 implementation.
