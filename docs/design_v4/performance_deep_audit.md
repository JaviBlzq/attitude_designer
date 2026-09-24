# V4 attitude-to-ground performance deep audit

## Scope

The product KPI is the engineering loop “edit attitude → Calculate → inspect footprint.” The representative case is a 561 km circular orbit, rectangular 1.5° × 0.5° sensor, roll ±6°, 0.1 s scientific step, and FMC either OFF or Slowdown 70%. Timing uses warm medians; no sample reduction or scientific approximation is used.

The supplied Phase P1 result was approximately 261 ms for FMC OFF, 604 ms for Slowdown 70%, and 1.4 ms for an ADCS-only re-solve. On the received branch, an immediately reproducible pre-P2 run measured 364.9 ms, 750.2 ms, and 249.4 ms for the isolated scalar geometry pass at 601 samples. The difference is whether orbit/frame work is reused by the calling workflow; it does not change the P2 conclusion.

## Scalar architecture and profile

The original `project_sensor_series()` loop called `project_footprint()` once per sample. Each footprint rebuilt sensor rays and the mounting rotation, rotated five small vectors, invoked the scalar WGS84 quadratic five times, converted each hit with a scalar Bowring iteration, and calculated polygon metrics with more small `cross`, `norm`, and `moveaxis` calls. The slowdown law correctly repeated geometry for nominal and final attitude.

At 601 samples, isolated scalar geometry was 252.2 ms and scalar FMC was 611.3 ms. At 10,000 samples those costs grew to 4.247 s and 10.425 s. Geometry accounted for roughly 92% of the relevant attitude-to-ground path in the deep profile.

## Phase P2 architecture

The vectorized path uses these dense arrays:

| Quantity | Shape |
|---|---|
| Satellite and sensor origins | `(N, 3)` |
| Body/Sensor-to-ECEF rotations | `(N, 3, 3)` |
| Cached local sensor rays | `(R, 3)` |
| ECEF rays and intersections | `(N, R, 3)` |
| Intersection validity | `(N, R)` |

Mounting orientation and local rays are held in a bounded 64-entry content cache keyed by immutable `SensorDefinition`. `matmul`/`einsum` apply the frame chain once to the complete batch. `intersect_rays_wgs84()` retains the stable smaller quadratic root and the scalar scale-relative tangent tolerance. `ecef_to_geodetic_batch()` retains Bowring initialization, per-point convergence, pole longitude zero, and the 12-iteration bound. Validity masks preserve VALID, PARTIAL, and NO_INTERSECTION semantics, and the center remains the boresight hit.

Footprint metrics and center ground motion are also batched. The only series-level Python loop left in geometry creates the existing immutable `InstantaneousFootprint`/`GroundIntersection` objects and structured events. `_differentiate_valid_runs()` retains a small loop over contiguous valid runs rather than samples.

## Phase P2 results

The 10,000-ray microbenchmark improved from 576.4 ms scalar to 3.793 ms vectorized, a 152× speedup. Geometry speedup stays near 23–25× from 601 through 10,000 samples.

| Samples | Scalar geometry | Vector geometry | Scalar FMC | Vector FMC | Full OFF after | Full 70% after |
|---:|---:|---:|---:|---:|---:|---:|
| 601 | 252.2 ms | 10.9 ms | 611.3 ms | 113.9 ms | 90.4 ms | 187.7 ms |
| 3,001 | 1,403.4 ms | 57.0 ms | 3,322.5 ms | 715.4 ms | 455.8 ms | 1,082.2 ms |
| 10,000 | 4,246.5 ms | 184.4 ms | 10,424.8 ms | 2,306.2 ms | 1,449.3 ms | 3,508.8 ms |

The primary 601-sample attitude-only update is 91.6 ms plus less than 0.001 ms for presentation conversion, below the 200 ms ideal target.

## Scientific equivalence

The scalar path remains as `_project_sensor_series_scalar()` and is exercised against the batch path for nadir, roll, pitch, mounting offset, horizon partial/no-hit, conical, antimeridian, FMC OFF, Slowdown 70%, and Ground Lock cases. Across the 601-sample end-to-end comparisons, the maximum observed absolute difference was `1.46e-8` in ground velocity (m/s). Center ECEF differed by at most `2.80e-9 m`, lat/lon by `2.85e-14 deg`, final attitude matrices by `5.18e-15`, body rates by `2.62e-14 rad/s`, and wheel torque by `5.60e-13 N·m`.

## Memory and remaining bottlenecks

Traced geometry peak memory rose from 1.48 to 1.79 MiB at 601 samples, 6.90 to 8.88 MiB at 3,001, and 23.05 to 29.57 MiB at 10,000. This is the expected cost of dense `(N,R,3)` batches and remains modest for the interactive use case.

After P2, orbit TEME/ECEF/geodetic/VVLH frame generation dominates FMC-OFF cold solves. For active FMC, the remaining dominant work is the sequential correction loop and its per-sample LOS verification; its semantics are intentionally unchanged in P2. Immutable footprint object construction is visible but small. ADCS and presentation remain negligible.
