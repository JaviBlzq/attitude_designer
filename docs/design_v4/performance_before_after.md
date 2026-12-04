# Phase P2 performance before/after

## Method

Windows workstation, Python 3.12.10, warm median measurements, 561 km circular orbit, roll ±6°, rectangular 1.5° × 0.5° sensor, and 0.1 s scientific timestep. The benchmark is `scripts/benchmark_attitude_ground_pipeline.py`; raw JSON/CSV is generated under `build/benchmarks` and is not a CI pass/fail gate.

## Kernel and stage results

| Measurement | Before scalar | After vector | Improvement |
|---|---:|---:|---:|
| 10,000 WGS84 rays | 576.408 ms | 3.793 ms | 152.0× |
| Geometry, N=601 | 252.200 ms | 10.869 ms | 23.2× |
| Geometry, N=3,001 | 1,403.374 ms | 57.032 ms | 24.6× |
| Geometry, N=10,000 | 4,246.523 ms | 184.388 ms | 23.0× |
| FMC law, N=601 | 611.338 ms | 113.909 ms | 5.37× |
| FMC law, N=3,001 | 3,322.479 ms | 715.449 ms | 4.64× |
| FMC law, N=10,000 | 10,424.755 ms | 2,306.210 ms | 4.52× |

FMC speedup is lower than isolated geometry speedup because the scientifically required correction loop remains sequential and still performs per-sample desired-LOS work.

## Full solve and interactive result

| Samples | Full OFF before | Full OFF after | Full 70% before | Full 70% after | Attitude update after |
|---:|---:|---:|---:|---:|---:|
| 601 | 364.862 ms | 90.405 ms | 750.184 ms | 187.703 ms | 91.611 ms |
| 3,001 | 1,817.128 ms | 455.802 ms | 3,866.236 ms | 1,082.173 ms | 464.065 ms |
| 10,000 | 5,378.418 ms | 1,449.264 ms | 11,433.779 ms | 3,508.784 ms | 1,442.497 ms |

The earlier P1 audit’s orbit-reused 601-sample baseline was approximately 261 ms OFF and 604 ms at 70% slowdown. The locally captured “before” table above includes the full received-branch solve path and is paired with the same benchmark environment used after P2.

## Peak traced geometry memory

| Samples | Scalar | Vector | Increase |
|---:|---:|---:|---:|
| 601 | 1.482 MiB | 1.790 MiB | 0.308 MiB |
| 3,001 | 6.897 MiB | 8.879 MiB | 1.982 MiB |
| 10,000 | 23.051 MiB | 29.575 MiB | 6.524 MiB |

## Maximum observed numerical differences

| Output | Maximum absolute difference |
|---|---:|
| Footprint-center ECEF | `2.80e-9 m` |
| Boundary latitude/longitude | `2.85e-14 deg` |
| Ground velocity ECEF | `1.46e-8 m/s` |
| FMC residual speed | `2.49e-9 m/s` |
| Final attitude matrix | `5.18e-15` |
| Body rate | `2.62e-14 rad/s` |
| ADCS wheel torque | `5.60e-13 N·m` |

The largest observed difference is far below repository acceptance tolerances. Corner order, boresight-center semantics, partial/no-hit status, antimeridian longitude representation, FMC composition, and ADCS results are preserved.

## Remaining cost

Orbit frame construction dominates FMC-OFF cold solves after P2. Active FMC is dominated by its required sequential correction/visibility work. Geometry result-object construction remains a small Python loop; no per-ray/sample Python loop remains in the numerical WGS84 projection core.

## Validation

- Targeted WGS84, footprint, FMC, mission-pipeline, and acceptance tests: 124 passed.
- Python 3.9.4 full suite: 453 passed, 2 skipped.
- Python 3.12.10 full suite: 453 passed, 2 skipped.
- Ruff passes for `src`, `tests`, and the updated benchmark/profile scripts.
- `compileall` passes for `src`, `tests`, and `scripts` under both Python versions.
