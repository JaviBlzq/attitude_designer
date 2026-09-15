# STK Attitude Designer v3 — Performance Implementation

## 1. Executive summary

The audited performance changes were implemented without changing the maneuver model,
ADCS physics, project format, or STK export semantics. On this Windows workstation, the
representative 5,700 s pipeline fell from 330.582 ms to 234.303 ms (1.41x), the 57,001-point
quaternion conversion fell from 34.311 ms to 2.602 ms (13.19x), quaternion sign unwrapping
fell from 52.082 ms to 2.166 ms (24.05x), and 500 Monte Carlo runs fell from 638.661 ms to
339.831 ms (1.88x). A rendered 100-update Matplotlib scrub fell from 25.709 s to 0.066 s in
the offscreen GUI harness.

The final suite result is **94 passed, 1 skipped**. The skipped test is the optional live STK
Python API integration; the core STK writer/parser tests pass.

## 2. Methodology and baseline

Measurements use `time.perf_counter()` medians after a warm-up. Core measurements were
taken from the same benchmark script, Python environment, preset, and process style before
and after production changes. The generated timeline inserts maneuver boundary samples, so
the actual counts (1,206, 12,026, and 57,238) are slightly above duration/dt + 1. GUI results
are offscreen elapsed-time measurements and should be used for before/after comparison, not
as a prediction of display FPS on every GPU.

Initial test command and result:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
# 83 passed, 1 skipped in 4.48 s
```

Core benchmark command:

```powershell
.\.venv\Scripts\python.exe scripts\benchmark_performance.py --memory --json docs\performance_after.json
```

GUI benchmark command:

```powershell
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe scripts\benchmark_gui.py --rendered-updates 100 --viewer-updates 1000
```

## 3. Core before/after results

All times are milliseconds unless noted.

| Workload | Baseline | Final | Speedup |
|---|---:|---:|---:|
| 120 s / 0.1 s attitude generation | 5.021 | 3.567 | 1.41x |
| 120 s / 0.1 s ADCS analysis | 1.699 | 1.005 | 1.69x |
| 120 s / 0.1 s full pipeline | 6.813 | 4.661 | 1.46x |
| 600 s / 0.05 s attitude generation | 33.292 | 19.452 | 1.71x |
| 600 s / 0.05 s ADCS analysis | 12.146 | 5.379 | 2.26x |
| 600 s / 0.05 s full pipeline | 45.102 | 24.685 | 1.83x |
| 5,700 s / 0.1 s attitude generation | 259.375 | 194.024 | 1.34x |
| 5,700 s / 0.1 s ADCS analysis | 70.060 | 37.667 | 1.86x |
| 5,700 s / 0.1 s full pipeline | 330.582 | 234.303 | 1.41x |
| Representative optimization | 29.083 | 23.445 | 1.24x |

The full-orbit figures include all existing maneuver-boundary and event processing; no
samples or calculations were dropped.

## 4. Quaternion hot paths

`unwrap_quaternion_signs` now computes all adjacent dot products in one NumPy operation and
applies the cumulative product of transition signs. This is mathematically equivalent to the
sequential double-cover correction, including multiple alternating flips. Empty and one-row
inputs remain supported and normalization is preserved.

The Euler conversion now evaluates vectorized half-angle equations directly and constructs a
SciPy `Rotation` from scalar-last quaternions. The implementation was derived from the actual
application convention: active body-to-reference `Rx(roll) Ry(pitch) Rz(yaw)`, equivalent to
SciPy's extrinsic lowercase `zyx` call with yaw, pitch, roll inputs. The generic formula in the
audit document was not copied blindly because it represented a different composition under
this application's convention.

| Samples | Euler conversion baseline | Final | Speedup | Unwrap baseline | Final | Speedup |
|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 0.590 | 0.051 | 11.57x | 0.914 | 0.037 | 24.70x |
| 10,000 | 5.799 | 0.274 | 21.16x | 9.088 | 0.259 | 35.09x |
| 57,001 | 34.311 | 2.602 | 13.19x | 52.082 | 2.166 | 24.05x |
| 100,000 | 60.286 | 5.036 | 11.97x | 91.330 | 3.774 | 24.20x |

## 5. Numerical and STK equivalence

The analytical converter was compared with `Rotation.from_euler("zyx", ...)` for identity,
pure axes, combined rotations, negative and multiply wrapped angles, near-singular ±90°
pitch, and 5,000 random triples. Maximum relative physical-rotation error was below
`9e-15` radians. A representative 2,401-sample combined-axis trajectory also compares body
rates at `2e-12` tolerance and body acceleration at `6e-11` tolerance.

Quaternion regression tests compare physical rotations rather than raw signs, prove exact
agreement with the former sequential unwrap, confirm unit norms and finite values, and cover
near-zero adjacent dot products. Existing STK tests confirm the same sample times, frame
metadata, monotonic time, normalized scalar-last output, and valid continuity. No STK export
code was modified.

## 6. Matplotlib GUI changes

Only the visible plot page is now built on a solution/control update. Other pages remain dirty
until first shown, after which tab selection displays current data and cursor time. Playback
updates only the active vertical cursor; it does not clear axes, recreate data lines, rescale,
or rebuild legends. The cursor is animated and blitted over a background refreshed by normal
draw/resize events, with a safe `draw_idle` fallback until a background exists.

| GUI operation (offscreen) | Baseline | Final |
|---|---:|---:|
| 100 rendered cursor updates | 25.709 s | 0.066 s |
| Initially populated plot pages | 4 | 1 |
| Line identities after scrub/tab cycles | Reused | Reused |
| Artist count before/after 100 tab changes | Not recorded | 3,306 / 3,306 |

The old “schedule 1,000 updates” number measured queued redraw requests, whereas the new path
performs immediate blits, so those scheduling values are not presented as a speedup.

## 7. PyVista and playback changes

Spacecraft and arrow meshes are static. Playback applies 4x4 `user_matrix` transforms to the
existing actors. Alignment and boresight rotations are cached by explicit keys, scalar Slerp
evaluation avoids a one-element array, vector scaling changes actor transforms at the current
playback time, and equal model geometry/wheel-axis requests are no-ops. Wheel geometry changes
have an explicit signature and rebuild only the affected wheel actors. Visibility still uses
`SetVisibility`.

| GUI operation (offscreen) | Baseline | Final | Speedup |
|---|---:|---:|---:|
| 1,000 viewer attitude updates | 0.208 s | 0.149 s | 1.39x |
| Actor count before/after playback, toggles, scales | 15 / 15 | 15 / 15 | Stable |
| Actor identities after those operations | Not recorded | All reused | — |

Calculation cadence and rendering cadence remain independent. The persisted calculation `dt`
creates scientific arrays, while `PlaybackController` drives preview at the configured FPS
(30 by default) and the viewer obtains orientation from Slerp at playback time. Scrubbing and
visual-only camera/vector/tab operations do not regenerate the solution.

## 8. Monte Carlo and optimization

Monte Carlo still retains only preallocated summary series and classifications; full ADCS
solutions are transient and are not accumulated. Each trial now shallow-copies the root config
and copies only the inertia, wheel, disturbance, settling, and pointing objects that uncertainty
propagation may mutate. The reaction-wheel geometry, rank, condition number, inverse or weighted
pseudoinverse are prepared once. Dynamic torque limits and their envelope are deliberately
recomputed per trial. Off-nadir attitude geometry is also prepared once because neither the
attitude nor boresight changes within a study.

The optimizer uses the same prepared wheel allocation across feasibility evaluations while
still regenerating every candidate attitude and ADCS result. It performs no plotting or 3D work
inside the numerical search. Prepared allocation carries a wheel geometry/weight/enabled-state
signature; a mismatched use raises instead of returning stale results.

| Study | Baseline | Final | Speedup |
|---|---:|---:|---:|
| Monte Carlo 10 | 13.832 ms | 7.982 ms | 1.73x |
| Monte Carlo 100 | 128.103 ms | 68.979 ms | 1.86x |
| Monte Carlo 500 | 638.661 ms | 339.831 ms | 1.88x |
| Monte Carlo 1,000 | Not measured at baseline | 681.389 ms | — |
| Optimization | 29.083 ms | 23.445 ms | 1.24x |

Seeded perturbations from the selective-copy path were compared against the old full-deepcopy
path. The perturbed configuration and every array, event, warning, interval, and summary field
in the resulting `AdcsSolution` were exactly equal. Random draw order, distributions,
percentiles, classifications, and study worker/cancel handling were not changed.

Tracemalloc peak memory was 0.473 MiB for 100 runs both before and after. For 500 runs it fell
from 0.511 MiB to 0.484 MiB. This confirms memory remains bounded rather than proportional to
run count.

## 9. Repeated-use and invalidation evidence

The GUI harness performed 1,000 scrubs, 100 plot-tab changes, 200 body-axis visibility changes,
25 scale changes, an equal geometry update, and a repeated wheel configuration update. Plot
artist count remained 3,306 and viewer actor count remained 15, with identities unchanged.

The memory harness ran three consecutive batches of 100 complete attitude plus ADCS
recalculations. Retained traced memory was 0.044, 0.119, and 0.120 MiB; peak memory stabilized at
1.722 MiB. The small one-time increase stabilized after the second batch, with no continuing
per-batch growth.

```powershell
.\.venv\Scripts\python.exe scripts\check_memory_growth.py --batches 3 --recalculations 100
```

The existing 180 ms single-shot calculation debounce and request IDs remain intact. Stale
calculation and study results are ignored. Camera, grid, vector visibility/scale, plot-tab,
resize, and playback signals stay on rendering paths and do not enter scientific generation.

## 10. Tradeoffs, remaining bottlenecks, and recommendations

- `analyze_adcs` still creates a transient full `AdcsSolution` per Monte Carlo trial. A future
  summary-only numerical kernel with caller-supplied buffers may improve large studies, but it
  should be added only with field-for-field equivalence tests; this change avoided that larger
  correctness risk.
- Monte Carlo remains single-process. At the current 0.68 s per 1,000 runs, process startup,
  serialization, GUI cancellation, and deterministic aggregation complexity were not justified.
- Timeline scan sampling, repeated boundary `isclose` checks, S-curve evaluation, SciPy SO(3)
  multiplication/logarithms for physical body kinematics, event scanning, and payload window
  construction are now the principal CPU work. They are valid future profiling targets.
- Full plot data updates intentionally clear and rebuild only the active axes. This preserves
  correct legends, event markers, limits, and autoscaling; artist reuse is restricted to the
  high-frequency cursor path where invalidation is unambiguous.
- PyVista mesh reconstruction remains necessary when a genuinely different custom model,
  generated spacecraft geometry, or wheel-axis configuration is selected.

Final verification:

```powershell
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m pytest -q
# 94 passed, 1 skipped in 4.05 s
```

Application command:

```powershell
.\.venv\Scripts\python.exe -m stk_attitude_designer
```
