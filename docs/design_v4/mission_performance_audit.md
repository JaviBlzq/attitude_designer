# Mission recalculation performance audit

## Scope and method

This audit measures the single `solve_mission()` pipeline on the representative v4 case: a 561 km circular Keplerian orbit, rectangular sensor, sinusoidal roll scan from -6° to +6°, 60 s duration, 0.1 s calculation step, and 601 output samples. Two configurations were measured: FMC off and FMC slowdown at 70%.

Measurements were taken on Python 3.12.10 using `perf_counter`, after one warm-up solve, as the mean of five runs. The reproducible instrumentation is in `scripts/profile_mission_pipeline.py`. A separate `cProfile` pass identified call-level hotspots; its totals are deliberately not compared with the lightweight timings because profiler overhead approximately doubles these short runs.

Inclusive stages overlap. In particular, FMC includes sensor projection and kinematics, while orbit propagation includes its frame conversions. Percentages therefore identify cost concentration and do not sum to 100%.

## Baseline, before behavior changes

| Stage | FMC off | Share | Slowdown 70% | Share |
|---|---:|---:|---:|---:|
| Total unified solve | 341.269 ms | 100.00% | 705.629 ms | 100.00% |
| Orbit propagation | 68.634 ms | 20.11% | 69.770 ms | 9.89% |
| VVLH frames | 45.983 ms | 13.47% | 46.707 ms | 6.62% |
| TEME to ECEF | 11.762 ms | 3.45% | 11.949 ms | 1.69% |
| ECEF to geodetic | 6.919 ms | 2.03% | 7.038 ms | 1.00% |
| Programmed attitude total | 0.987 ms | 0.29% | 1.000 ms | 0.14% |
| Timebase | 0.039 ms | 0.01% | 0.043 ms | 0.01% |
| Programmed frame conversion | 0.054 ms | 0.02% | 0.054 ms | 0.01% |
| FMC total | 266.277 ms | 78.03% | 628.458 ms | 89.06% |
| Sensor geometry (all passes) | 262.181 ms | 76.83% | 528.352 ms | 74.88% |
| Body kinematics | 3.830 ms | 1.12% | 8.080 ms | 1.15% |
| ADCS total | 1.783 ms | 0.52% | 1.868 ms | 0.26% |
| ADCS engine | 1.193 ms | 0.35% | 1.234 ms | 0.17% |
| Reaction-wheel allocation | 0.139 ms | 0.04% | 0.163 ms | 0.02% |
| Momentum/RPM integration | 0.072 ms | 0.02% | 0.077 ms | 0.01% |
| Final attitude assembly | 0.127 ms | 0.04% | 0.152 ms | 0.02% |
| Summary | 0.375 ms | 0.11% | 0.410 ms | 0.06% |
| Presentation conversion | 0.002 ms | <0.01% | 0.002 ms | <0.01% |

The cProfile pass confirmed the dominant path as `project_sensor_series` → `project_footprint` → `intersect_ray_wgs84`, with repeated NumPy cross products. Slowdown mode performs two sensor-series projections (nominal and FMC-adjusted) instead of one. The next meaningful cost is orbit-frame construction, especially `construct_vvlh_frame`.

A follow-up instrumented run labeled the two geometry passes independently. FMC-off nominal geometry took 253.990 ms (76.75% of that run) and has no distinct final pass because final equals nominal. At 70% slowdown, nominal geometry took 277.613 ms (37.65%) and final geometry took 276.720 ms (37.53%). Their near-equal cost explains why enabling active FMC approximately doubles geometry work. The different aggregate wall time in this diagnostic run reflects normal workstation load; the five-run baseline above remains the before/after comparison reference.

ADCS is already structured efficiently for this workload: the prepared wheel allocator is reused and the time-series allocation is vectorized. Maximum feasible slowdown is not part of a normal solve. The normal summary initializes `s_max` to `None`; only the separate explicit maximum-slowdown study invokes that search.

## Change and result

The high-value change was recalculation orchestration, not alteration of the scientific equations:

- Startup, project loading, presets, WGS84 enablement, TLE/orbit edits, sensor edits, FMC edits, spacecraft/ADCS edits, and maneuver edits now update configuration and mark results `NO SOLUTION` or `STALE` without solving.
- Calculate/Recalculate starts exactly one worker solve. While it runs, the action is disabled and the UI remains event-loop responsive.
- Every physical edit advances the project revision, immediately superseding any in-flight result. A worker result is published only when both request and revision still match.
- Map, 3D, plot, camera, layer, cursor, and navigation actions remain presentation-only and do not solve.
- Normal Calculate does not run the maximum-slowdown optimizer.

Post-change measurements were 337.637 ms for FMC off and 694.398 ms for slowdown 70%, versus 341.269 ms and 705.629 ms at baseline. These differences (-1.06% and -1.59%) are ordinary run-to-run variation because the numerical pipeline was intentionally unchanged. The important interactive improvement is that a sequence of edits now performs zero solves instead of one full 0.34–0.71 s solve after each debounce pause; the cost is paid once, explicitly, when the user requests current results.

Numerical equivalence is preserved by construction: no orbit, frame, footprint, FMC, attitude, ADCS, allocation, integration, or summary equation was changed. For an identical project, Calculate still calls the same unified `solve_mission()` entry point, and the existing mission/acceptance numerical-tolerance tests pass unchanged.

The post-change stage distribution remained stable: sensor geometry was 257.768 ms (76.35%) off and 520.740 ms (74.99%) at 70% slowdown; orbit propagation was 69.089 ms (20.46%) and 69.074 ms (9.95%); FMC inclusive time was 262.168 ms (77.65%) and 618.644 ms (89.09%); ADCS total was 1.799 ms (0.53%) and 1.698 ms (0.24%). Presentation conversion remained below 0.002 ms.

## Optimization decision

No numerical kernel was rewritten in this change. Sensor-footprint vectorization is the clear candidate for a future focused optimization, but it touches WGS84 ray intersection and polygon metrics where a seemingly mechanical rewrite can change miss handling, ordering, or floating-point behavior. The measured ADCS and summary costs are too small to justify added complexity. Keeping the validated equations intact while eliminating unsolicited solves gives the largest user-visible improvement with the lowest correctness risk.

Regression coverage verifies explicit calculation, stale-state behavior, WGS84/TLE/sensor edit behavior, one pipeline call per button press, view-only actions, superseded-result rejection, background execution state, and exclusion of maximum-slowdown search from normal solves.
