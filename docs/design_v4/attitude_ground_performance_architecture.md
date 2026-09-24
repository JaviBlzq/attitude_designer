# Attitude-to-ground performance architecture

## Feed-forward data flow

```text
Project + scientific timebase
        |
        +--> orbit propagation and ECEF/VVLH frames ------+
        |                                                 |
        +--> programmed attitude -------------------------+--> batch sensor geometry
                                                               |
                                      FMC OFF: nominal == final|
                                      FMC ON: nominal -> law -> final
                                                               |
                                        ground motion -> ADCS -> MissionSolution
```

One mission request owns one canonical timebase and one orbit series. FMC OFF performs one sensor projection; active FMC performs exactly one nominal and one final projection. Summary and presentation consume published arrays and do not recompute geometry.

## Batch geometry

`project_sensor_series()` precomputes the invariant sensor-to-body matrix and local rays, composes all Sensor-to-ECEF rotations as `(N,3,3)`, transforms rays to `(N,R,3)`, and invokes one batch WGS84 kernel. Validity is an `(N,R)` mask. The first ray is always the boresight center and subsequent rays retain sensor boundary order.

The WGS84 kernel normalizes directions, evaluates the existing scaled ellipsoid quadratic, accepts tangency with the existing tolerance, uses the stable first-forward-root expression, and converts only valid hits with vectorized Bowring refinement. Batched polygon metrics and tangent-plane ground velocity reuse the ECEF hit arrays.

## Cache and invalidation boundaries

- Sensor local rays and mounting matrices are cached by immutable sensor definition, bounded to 64 configurations.
- Orbit reuse is scientifically valid only when orbit definition, epoch, and exact scientific timebase match.
- Attitude edits invalidate programmed attitude, both geometry passes, FMC, final attitude, and ADCS, but not an otherwise identical orbit.
- Sensor edits invalidate geometry onward.
- ADCS-only edits can reuse orbit, attitude, and geometry.
- UI presentation never calls the scientific pipeline.

## Reference path

`project_footprint()` and `_project_sensor_series_scalar()` retain the scalar equations for focused scientific regression. They are not selected by product execution. The benchmark can time both paths without changing product configuration.
