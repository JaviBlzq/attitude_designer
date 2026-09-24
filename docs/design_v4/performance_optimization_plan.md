# V4 performance optimization plan

## Product objective

Keep the 601-sample “change attitude → Calculate → inspect footprint” loop below 200 ms without changing the 0.1 s scientific timestep, model fidelity, or mission equations.

## Completed phases

### P1 — reuse and invalidation

The design separates orbit, attitude/geometry, and ADCS invalidation boundaries. The supplied P1 audit reported approximately 261 ms FMC OFF, 604 ms Slowdown 70%, and 1.4 ms for an ADCS-only re-solve. Orbit reuse remains conditional on the exact orbit definition, epoch, and timebase.

### P2 — vectorized sensor/WGS84 engine

Completed in this change:

- cached sensor local rays and mounting matrix;
- batched Sensor-to-ECEF rotation;
- batched WGS84 quadratic intersection with validity masks;
- batched Bowring ECEF-to-geodetic conversion;
- batched rectangular/conical metrics;
- batched tangent-plane ground-motion decomposition;
- retained scalar reference path;
- scalar/vector end-to-end equivalence tests;
- median JSON/CSV benchmark at 601, 3,001, and 10,000 samples.

Acceptance result: 601-sample attitude-only latency is 91.6 ms, isolated geometry is 10.9 ms, and FMC Slowdown full solve is 187.7 ms. No scientific resolution was reduced.

## Deferred work

Stop after P2 for product evaluation. Potential future work must be separately profiled and scoped:

1. Vectorize orbit frame generation if cold/full solves, rather than attitude-only updates, become the priority.
2. Examine the active-FMC sequential correction loop without changing its two-iteration composition or visibility checks.
3. Consider a lighter internal footprint storage representation only if immutable object construction becomes material.
4. Revisit a native backend only under the criteria in `native_compute_backend_tradeoff.md`.

Do not add brittle wall-clock CI assertions. Retain deterministic scientific equivalence gates and use `scripts/benchmark_attitude_ground_pipeline.py` for trend measurements.
