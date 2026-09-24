# v4 implementation progress

## Phase 6 decisions before implementation

- P6-01: the existing timeline engine remains the source of the programmed
  attitude and its exact event boundaries. The unified solver injects FMC
  start/ramp/end boundaries into that same build, then propagates orbit on the
  returned array. This is the one canonical mission timebase; the apparent
  ordering difference from the conceptual Orbit-first diagram is limited to
  building time/program commands and does not introduce an orbit dependency.
- P6-02: `mission_geometry.enabled` is an explicit opt-in and defaults to false.
  Migration from every v1/v2/v3 project adds no synthetic orbit, sensor or FMC.
  When disabled, the unified entry point returns the bitwise legacy programmed
  attitude and does not inject FMC timestamps or run mission/ADCS stages.
- P6-03: each request solves an in-memory project snapshot. A canonical SHA-256
  configuration digest supplies the deterministic revision ID unless the caller
  provides its own plain revision/request identifiers. Core code has no Qt state;
  `MissionSolution.belongs_to(...)` supports stale-worker rejection later.
- P6-04: expected input/configuration failures return a partial structured result;
  geometry and actuator infeasibility remain completed scientific results with
  separate Geometry/ADCS/FMC statuses. Shape/time/ownership violations raise
  `MissionInvariantError` because they indicate a programming defect.
- P6-05: retain the repository-native integer `version: 4` envelope and add the
  explicit semantic `schema_version: 4.0.0`. Migration is copy-based and
  deterministic. The pyramid cant field is always degrees from body +Z.
- P6-06: an ordinary solve evaluates the requested FMC and ADCS once. `s_max`
  remains a separate Phase 5 trade-study API that can consume the orbit and
  programmed geometry from `MissionSolution`; it is never run on every edit.

## Phase 5 decisions before implementation

- P5-01: reuse the existing `I alpha + omega x (I omega)` rigid-body engine and
  its additive disturbance-load convention, as explicitly required by the Phase 5
  request. Doc 10's wheel gyroscopic coupling is outside this selected preliminary
  model; initial wheel bias is propagated in H/RPM, not fed back into rigid torque.
- P5-02: wheel torque is scalar rotor-axis torque; spacecraft torque is `-A tau`.
  Preserve the existing zonotope support diagnostic for compatibility, but expose
  pure-axis authority separately by bounded linear programming with zero transverse
  torque. Weighted minimum-norm allocation remains the production allocator.
- P5-03: preserve the existing pyramid cant measured FROM +Z, default
  arccos(1/sqrt(3)) = 54.735610317 degrees, azimuths 45/135/225/315 degrees.
  Doc 10's elevation convention is complementary and must not silently replace it.
- P5-04: Doc 18's forced PASS and 29.5 mNm peak omit the Roll demand. The specified
  6-degree, 0.1 Hz scan alone requires approximately 0.165 Nm around X for Ixx=4.
  Four isotropic 50 mNm wheels provide only 4*0.05/sqrt(3)=0.11547 Nm pure X
  authority. The small-wheel acceptance must FAIL; larger wheels must PASS.
- P5-05: arbitrary coupled-wheel feasibility need not be monotone in slowdown.
  Search evaluates the real pipeline on a bounded grid at the requested resolution;
  optional bisection requires an explicit monotonic assumption and sampled bracket
  checks. Ground Lock is evaluated separately because Phase 4 deliberately gives it
  different acquisition/cross-track semantics from Slowdown(s=1). No law is weakened.
  Numerical search results are sampled bounds, not a proof excluding narrow islands.

## Scope and baseline

The complete v4 design (01–20 and design_report) has been read. The current
delivery is **Phase 1**, as requested in the final instruction. Phases 2–8 remain
pending. Work stays on `feature/v4-mission-geometry`; no merge or release.

Before changes, `.venv-py39/Scripts/python.exe -m pytest tests/ -q`:
**186 passed, 2 skipped**, 14 third-party Matplotlib/Pyparsing warnings.
Skips: unavailable PyVista backend and optional STK Python API.

## Scientific discrepancy register (decisions precede affected behavior changes)

### P1-01: GMST polynomial — correction adopted for Phase 1

- Exact statement (05, section 4.1):
  `24110.54841 + 8640184.812866 * T_0 + 0.093104 * T_0^2 - 6.2e-6 * T_0^3`,
  with `T_0 = (JD - 2451545.0) / 36525.0`.
- Problem: at J2000 noon it gives 100.460618375 degrees, not 280.460618375;
  it also omits the daily rotation. This is not an arbitrary-time GMST formula.
- Correction: Vallado IAU-82 seconds polynomial with constant `67310.54841`
  and linear coefficient `876600*3600 + 8640184.812866`.
- Justification: [Vallado/CelesTrak gstime implementation](https://raw.githubusercontent.com/CelesTrak/fundamentals-of-astrodynamics/main/software/matlab/gstime.m).
  Tests use J2000, quarter-day rotation and an independent published example.
- Impact: correct longitude and Earth-relative velocity; no existing v1–v3
  behavior changes. UTC approximates UT1. No EOP, polar motion, LOD or small
  equation-of-equinoxes terms; this is nominal PEF treated as ECEF, not ITRF.

### P1-02: Bowring accuracy — refinement adopted for Phase 1

- Exact statement (06, section 3): "Bowring's primary formula is already
  accurate to $< 10^{-10}\text{ m}$ for $h < 1000\text{ km}$."
- Problem: evaluating its own equations at latitude 45 degrees and altitude
  561 km produces latitude error 3.42367e-10 radians (about 2.38 mm).
  This fails the required 1 micrometre roundtrip gate (15 extends to 2000 km).
- Correction: retain Bowring's initial estimate and refine latitude using the
  geodetic defining equation `atan2(z + e² N sin(latitude), hypot(x,y))` until
  convergence. Use the specified hemisphere-stable altitude branches.
- Justification: substituting the forward equations gives this fixed point;
  convergence is checked, not assumed. The original acceptance tolerance stays.
- Impact: several bounded scalar iterations; no dependency or public convention
  change. Origin/deep-interior unsupported coordinates raise explicit errors.

### P1-03: package paths — existing namespace retained

- Exact statements: 03 uses `src/stk_attitude_designer/`; 19 Phase 1 uses
  `src/attitude_designer/geometry/frames.py`.
- Problem: the latter namespace does not exist in the installed application.
- Correction: add `geometry/wgs84.py` and `geometry/frames.py` within the existing
  `stk_attitude_designer` namespace. No duplicate package or frame implementation.
- Justification/impact: preserves packaging and imports, while meeting Phase 1
  separation from UI. Orbit code in Phase 2 will import these frame primitives.

### P1-04: polar VVLH benchmark sign — correction adopted during validation

- Exact statement (05, section 7, Polar Orbit VVLH): for `r=[0,0,R]`,
  `v=[-V,0,0]`, the table requires `y=[0,-1,0]`, `x=[-1,0,0]`, `z=[0,0,-1]`.
- Problem: those rows have determinant -1. The specified defining equation
  `y = (v cross r)/|v cross r|` gives `[0,+1,0]`, not `[0,-1,0]`.
- Correction: change only the new test's polar expected Y to `[0,+1,0]`.
- Justification: `(-X) cross (+Z) = +Y`; with X=-X and Z=-Z this gives
  `X cross Y = Z` and determinant +1 as required by the same specification.
- Impact: no production change needed; the implemented defining equations were
  already correct. Initial targeted run: 58 passed, one explained test failure.
  The original design documents remain unmodified.

### Later-phase issues requiring resolution before implementation

- 07 calls sensor X "across-track", but 05 defines body X along-track and default
  sensor mounting identity. Axis labels/ray ordering need reconciliation.
- 08/09 retard the entire programmed ground curve but also promise preserved
  roll scanning/along-track-only compensation. Those are not generally equivalent.
- With the specified ramp, the integrated retarded time for Ground Lock advances
  during entry; it does not lock the point at activation. At exit, accumulated
  lag does not vanish when slowdown returns to zero. A C2 acquisition/recovery
  definition is needed; no reset/jump or moving lock point may be hidden.
- 09 constructs an active boresight-to-LOS correction but multiplies it as a
  passive transform. Its inverse is required under 05's passive convention.
  Lie kinematics must likewise use actual body-to-inertial rotations, not
  misinterpret passive body-relative-to-VVLH matrices as inertial attitude.
- 10 assumes feasibility is monotone in slowdown. Coupled configured-wheel
  dynamics do not guarantee that assumption; a search must verify its brackets.
- 18's forced FEASIBLE roll scenario is suspect: 6-degree, 0.1 Hz roll with
  Ixx=4 requires peak roll acceleration torque about 0.1654 Nm before FMC;
  the specified 54.74-degree pyramid with four 0.05 Nm wheels has only about
  0.0816 Nm roll authority. Actual dynamics must determine status.
- 14 injects a synthetic orbit for legacy files; the user's explicit instruction
  forbids unexpectedly enabling such geometry. Legacy geometry stays disabled.

These are review findings, not changes to the specification or implementation of
later phases. Each requires its full decision record before production changes.

## Phase 1 — COMPLETE: WGS84 geometry and reference frames

- Objective: independent numerical primitives with explicit SI units and passive
  transform directions; no UI, sensor polygons, propagation or FMC yet.
- Files changed: `src/stk_attitude_designer/geometry/{__init__,wgs84,frames}.py`,
  `tests/unit/test_wgs84_geometry.py`, `tests/unit/test_reference_frames.py`,
  this progress log.
- Scientific decisions: P1-01–04 above; WGS84 ellipsoid, geocentric VVLH nadir,
  ECEF-velocity-defined along-track (not inertial LVLH); distinguish no hit
  (`None`) from malformed/singular geometry (`ValueError`).
- Implementation: WGS84 defining constants, forward/inverse geodetic conversion,
  surface normals, stable first-forward ray root, incidence/elevation/off-nadir,
  corrected GMST, TEME state rotation including velocity transport, and immutable
  right-handed VVLH axes. No existing production files or dependencies changed.
- Validation: **59 new tests pass** on Python 3.9.4 and 3.12.10. The 10,000-point
  latitude/longitude/height grid covers 0–2000 km and satisfies the unchanged
  <1 micrometre ECEF roundtrip gate. Additional cases cover exact/near poles,
  geodetic versus geocentric nadir, GEO, equatorial/polar rays, grazing hit/miss,
  first-root selection, symmetric four-ray projection, malformed geometry,
  immutable arrays, 200 random VVLH bases, retrograde signs, existing active
  attitude compatibility, Earth-relative versus inertial velocity, and stationary
  GEO velocity transport.
- Independent reference: GMST82 matches the [ERFA/SOFA test value](https://github.com/liberfa/erfa/blob/master/src/t_erfa_c.c)
  `1.754174981860675096 rad` at JD `2400000.5 + 53736.0` within 1e-12 rad.
  State-transform signs and transport follow [Vallado TEME-to-ECEF](https://raw.githubusercontent.com/CelesTrak/fundamentals-of-astrodynamics/main/software/matlab/teme2ecef.m)
  reduced to zero polar motion/LOD and `eqeterms=0`, using the independent angle.
- Full regression: **245 passed, 2 skipped**, on both Python versions. The same
  optional PyVista/STK skips remain; Python 3.9 has 14 existing third-party
  warnings, Python 3.12 has one PyVista future warning. No unexplained failures.
- Static validation: `ruff check src tests` passes. New Python files formatted
  with Ruff; the package remains compatible with Python 3.9.4.
- Remaining limitations: nominal PEF-as-ECEF, not ITRF; no terrain/EOP. DUT1
  sensitivity is approximately 465 m per second at the equator (0.9 s gives
  approximately 420 m), separate from numerical test tolerances. Ray origins
  must be exterior; inverse geodetic deep-interior radius < b/2 is unsupported.
  Invalid geometry is an explicit ValueError at this numerical API boundary;
  structured UI events and invalid-polygon suppression belong to later phases.
- Next step: Phase 2 (SGP4/Kepler propagation), after this Phase 1 delivery.
  Review the later-phase findings before their respective implementation.

### Reproduction commands (PowerShell, repository root)

```powershell
.venv-py39/Scripts/python.exe -m pytest tests/unit/ -q
.venv-py39/Scripts/python.exe -m pytest tests/ -q
.venv/Scripts/python.exe -m pytest tests/unit/ -q
.venv/Scripts/python.exe -m pytest tests/ -q
.venv-py39/Scripts/python.exe -m ruff check src tests
.venv-py39/Scripts/python.exe -m ruff format --check src/stk_attitude_designer/geometry tests/unit
```

No final v4 implementation report is created: it would incorrectly imply that
all eight phases, mission UI, propagation, sensor/FMC and ADCS integration exist.

## Phase 2 — COMPLETE: orbit propagation

- Commit: `9fdc181` — `feat(v4): add orbit propagation with SGP4 and Keplerian fallback`.
- Architecture: UI-independent `OrbitPropagator` abstraction with WGS72
  `SGP4Propagator`, preliminary unperturbed `KeplerianPropagator`, split-JD UTC
  time utilities, and immutable `OrbitStateSeries` on one relative timebase.
- Outputs: TEME/TEME-like SI states, Phase 1 ECEF states, WGS84 geodetic satellite
  coordinates, wrapped and analytically unwrapped longitudes, and the Phase 1
  Earth-relative VVLH matrix at every sample.
- SGP4 validation: strict 69-column ASCII input, checksums, matching catalog IDs,
  valid epoch day, WGS72 initialization, metadata exposure, vectorized evaluation,
  SI conversion and structured first-failure errors including code and time.
  The AIAA-2006-6753 Vanguard 1 states at epoch and +360 minutes match the official
  `tcppver.out` reference within 0.01 m position and 1e-5 m/s velocity.
- Keplerian validation: mean-anomaly propagation, bounded Newton solve, stable
  eccentric-anomaly PQW state and standard PQW-to-IJK rotation. Circular closure,
  near-circular behavior and five-period eccentric conservation all pass the
  1e-12 relative energy/angular-momentum criteria.
- Time/persistence: timezone-aware UTC is mandatory; t=0 maps exactly to scenario
  epoch. Negative offsets, midnight, leap day and microseconds are tested.
  `Project.orbit` is optional and round-trips TLE or Keplerian definitions; missing
  orbit remains `None`, so legacy projects do not acquire synthetic geometry.
- Dependency: added only `sgp4>=2.20,<3`; Python 3.9 lock uses tested `sgp4==2.25`
  and Python 3.12 validation used 2.27.
- Tests: 31 Phase 2 tests; 90 targeted Phase 1/2 tests pass. Full suite on both
  Python 3.9.4 and 3.12.10: **276 passed, 2 skipped**. Existing optional PyVista
  and STK skips remain. `ruff check src tests` passes.
- Known limitations: SGP4 TLE validity remains operationally limited around its
  epoch. The Keplerian propagator deliberately has no J2, drag or precession and
  treats its user-defined inertial IJK axes as TEME-like solely for the common
  lightweight Earth-rotation pathway. Phase 1 remains nominal PEF-as-ECEF.
- Files changed: `pyproject.toml`, `requirements-py39.txt`,
  `domain/{orbit,project,__init__}.py`, `orbit/{__init__,base,time_utils,
  sgp4_propagator,keplerian_propagator}.py`,
  `tests/unit/test_orbit_propagation.py`, and this progress log.
- Next step: Phase 3 sensor rays, mounting, WGS84 footprint and ground motion.

### P3-01: sensor transverse-axis labels — correction adopted before Phase 3

- Exact statements: Doc 05 defines VVLH/Body `+X` along-track, `+Y` cross-track
  and nominal Body=VVLH. Doc 07 defines Sensor `+X` across-track, `+Y`
  along-track while also requiring identity default mounting Sensor-to-Body.
- Problem: both axis label sets cannot be true under an identity mounting. A raw
  X/Y swap is additionally a reflection unless one transverse sign is reversed.
- Correction: preserve the Phase 1 frame contract and Doc 07's identity mounting:
  Sensor `+X` is along-track, Sensor `+Y` is cross-track, Sensor `+Z` boresight.
  `fov_cross_track_deg` therefore perturbs Sensor Y and
  `fov_along_track_deg` perturbs Sensor X. Corner winding stays explicit.
- Justification: positive body roll about along-track X moves boresight across
  track, while positive pitch about cross-track Y moves it along track. This is
  consistent with the existing validated active Body-to-VVLH rotation convention.
- Impact: only new v4 sensor code; no Phase 1 or legacy behavior changes. Mounting
  remains an independent, explicit Sensor-to-Body rotation.

### P3-02: mounting-offset magnitude — physical correction adopted

- Exact statement (Doc 07, section 3): a 1 m body mounting offset at >500 km
  altitude causes "< 2 mm ground variance".
- Problem: under parallel nadir pointing, translating the optical origin laterally
  by 1 m translates the surface intercept by approximately 1 m, not 2 mm.
- Correction: transform and apply the full offset to the ray origin with no
  attenuation heuristic. Tests verify origin and intercept displacement.
- Impact: physically correct millimetre-valued input handling; zero-offset
  acceptance cases are unchanged.

## Phase 3 — COMPLETE: sensor geometry and WGS84 footprint

- Commit: `6a093b9` — `feat(v4): add sensor geometry and WGS84 footprint projection`.
- Architecture: immutable `SensorDefinition`, `InstantaneousFootprint` and
  `MissionGeometrySolution`; UI-independent Sensor-to-Body-to-VVLH-to-ECEF ray
  projection; ground-motion logic remains separate from orbit and attitude.
- Optics: normalized rectangular and conical boundary rays, fixed +Z boresight,
  explicit 321 mounting rotation and full body-frame mounting translation.
  Rectangular corner order/winding follows P3-01.
- Geometry: reuses Phase 1 WGS84 intersection exclusively. `VALID` creates an
  ordered polygon; `PARTIAL` and `NO_INTERSECTION` retain counts and structured
  events but expose an empty polygon. No limb fallback or fake surface point.
  Center is always the boresight intersection, never averaged latitude/longitude.
- Metrics: Doc 07 central-angle distances yield **14.6879 km** cross-track and
  **4.8957 km** along-track for the 561 km acceptance case. Area uses triangulated
  central-surface solid angle with WGS84 semi-major radius (not a flat map plane).
  This is a preliminary surface-area metric, not a full ellipsoidal geodesic area.
- Ground motion: differentiates footprint-center ECEF positions, projects the
  result onto the WGS84 surface tangent, and resolves it against tangent-projected
  VVLH along/cross axes. It never differentiates longitude or substitutes satellite
  velocity. Nominal SSO median is **7042.9 m/s**, within the 7.02±0.05 km/s gate.
- Attitude integration: consumes existing STK reference-to-body quaternions by
  inversion to the validated active Body-to-VVLH convention. Nadir, Roll, Pitch,
  combined rotations, a ±6 degree existing roll scan and mounting are tested.
  One mission timebase is enforced.
- Persistence: optional `Project.sensor` round-trips; legacy absence stays `None`.
- Tests: 29 Phase 3 tests; 119 targeted Phase 1–3 tests pass. Full suite on Python
  3.9.4 and 3.12.10: **305 passed, 2 skipped**. An initially exposed SciPy-version
  test-shape difference was corrected explicitly; no production regression.
  `ruff check src tests` passes.
- Known limitations: no limb-boundary interpolation, accumulated coverage union,
  terrain or exact ellipsoidal polygon area. Antimeridian-safe ECEF is canonical;
  wrapped and continuous boundary longitude representations are both exposed.
- Files changed: `domain/{sensor,mission_solution,project,__init__}.py`,
  `geometry/{sensor_footprint,ground_track}.py`,
  `tests/unit/test_sensor_footprint.py`, and this progress log.
- Next step: Phase 4 FMC pointing, desired/achieved motion diagnostics and final
  body kinematics; no actuator feasibility or target tracking.

### P4-01: ramped Ground Lock activation and recovery — correction adopted

- Exact statements: Doc 09 defines `tau` by integrating `1-s_eff` and also claims
  Ground Lock remains at `p_nom(t_start)`; the user requires capture of the
  instantaneous activation point and C2 entry/exit without rate jumps.
- Problem: during the specified entry ramp `s_eff<1`, so the integral advances and
  cannot remain at `t_start`. At exit, the accumulated lag remains when `s_eff`
  returns to zero; resetting it would create a pointing jump. Exact stationarity
  from the first activation instant would itself require a rate discontinuity.
- Correction: capture `p0=p_nom(t_start)`. During entry, use quintic C2 blending
  from current nominal motion to p0; hold p0 exactly between ramp boundaries;
  during exit, release from p0 with velocity scaled by `1-s_eff` and retain the
  accumulated along-track phase lag after the window.
- Justification: quintic value/first/second derivatives match at both ends, so the
  attitude can begin with nominal rate, acquire the captured point, dwell, and
  recover nominal ground speed without an unphysical catch-up slew or hidden
  state reset. The Ground Lock accuracy gate applies to the settled dwell.
- Impact: Ground Lock semantics now satisfy the user's higher-priority activation
  rule and are not target tracking. The fixed point is never user-selected.

### P4-02: along-track slowdown versus retarded roll phase — correction adopted

- Exact statements: Docs 08/09 retard the full programmed ground curve
  `p_nom(tau)`, while also requiring a simultaneous ±6 degree roll scan to remain
  at its current phase and the user requires along-track slowdown.
- Problem: retarding the full curve retards the cross-track roll oscillation too,
  so it cannot preserve the programmed scan phase.
- Correction: derive nominal ECEF tangent velocity and scale only its VVLH
  along-track component by `(1-s_eff)`; preserve the current cross-track component.
  Integrate this velocity on WGS84 through entry/hold/exit and, after release,
  retain the accumulated spatial lag while continuing at nominal ground speed.
- Justification: this implements the explicitly requested ground-motion component,
  keeps Roll cross-track sweep, and never scales spacecraft TEME/ECEF velocity.
- Impact: Slowdown and Ground Lock have deliberately distinct semantics: Ground
  Lock freezes the full center point; Slowdown controls along-track motion.

### P4-03: active composition order — correction adopted

- Exact statements: Doc 05 and Phase 1 use active Body-to-reference rotations in
  existing code, while Docs 05/07 show passive formulas and Doc 09 writes
  `R_final=R_fmc R_prog` for a correction constructed in programmed-body axes.
- Problem: a correction expressed in programmed-body coordinates must multiply on
  the right of active Body-to-VVLH; left multiplication would express it in VVLH.
- Correction: find minimal active `D` mapping the mounted boresight in Body to the
  desired LOS expressed in programmed Body, then compose `R_final=R_prog @ D`.
- Justification: direct verification is `R_final @ b_body = u_des_vvlh`; SciPy
  quaternion composition and matrix multiplication agree exactly.
- Impact: correct non-commuting Roll/Pitch/Yaw composition; no Euler-angle addition.

### P4-04: inertial kinematics input — correction adopted

- Exact statement: Doc 09 extracts body rates directly from matrices described as
  attitude "relative to VVLH", while later ADCS requires physical body rates.
- Problem: differencing Body-to-VVLH omits orbital-frame angular velocity.
- Correction: build Body-to-TEME at every sample through
  `R_ECEF_to_TEME @ R_VVLH_to_ECEF @ R_Body_to_VVLH`, then use the existing
  validated SO(3) logarithm/derivative machinery.
- Impact: output rates are approximate inertial body rates consistent with the
  Phase 1 lightweight TEME/ECEF fidelity; nominal and final rates are both exposed.

### P4-05: Roll footprint sweep and Ground Lock — constraint precedence

- Exact requirements: validation calls for Roll ±6 degrees plus Ground Lock,
  while Ground Lock requires a fixed footprint-center point.
- Problem: Roll about Body X moves the +Z boresight cross-track. A center that
  continues that sweep cannot simultaneously remain at one WGS84 point. The single
  remaining attitude degree of freedom about the locked LOS is not the same as the
  specified Body-X Roll motion.
- Correction: in Slowdown mode, preserve cross-track motion and Roll amplitude as
  required by P4-02. In Ground Lock, the fixed captured center is the dominant
  constraint; the vector correction necessarily cancels its programmed cross-track
  motion and emits `GROUND_LOCK_SUPPRESSES_FOOTPRINT_SCAN` when applicable.
- Justification: this is an explicit constraint conflict, not a reason to relabel a
  moving footprint as locked. Rotation composition remains exact and test-covered.
- Impact: Ground Lock + Roll is supported and diagnosed, but does not falsely claim
  simultaneous center sweep and stationarity.

## Phase 4 — COMPLETE: FMC pointing law and ground-motion control

- Commit: `35144ad` — `feat(v4): add FMC pointing law and ground-motion control`.
- Architecture: UI-independent `PointingLaw`, `ProgrammedAttitudeLaw` and `FMCLaw`;
  immutable `FMCConfig`/`FMCResult`; optional project persistence; explicit nominal,
  desired and achieved geometry and kinematic diagnostics on the mission timebase.
- Modes: `OFF` and `s=0` are bitwise nominal; `SLOWDOWN` scales only the footprint
  along-track tangent velocity by `1-s`; `GROUND_LOCK` captures the valid footprint
  center at activation and holds it during the settled dwell. No target fields,
  catalogs, scheduling or target-tracking law were added.
- Solver: integrates desired ECEF tangent ground motion on WGS84, solves the physical
  sensor-origin LOS, verifies the first ellipsoid hit to 5 cm by default, enforces an
  off-nadir limit, and emits structured geometry errors instead of fake solutions.
  Mount translation is included in two correction iterations.
- Rotation/kinematics: the minimal active correction is composed on the right as
  `R_final = R_programmed @ D_body`; no Euler angles are added. Final and nominal
  physical Body-to-TEME rates/accelerations use the existing SO(3) machinery and
  include orbital-frame motion at Phase 1 TEME/ECEF fidelity.
- Transitions: quintic `10u^3-15u^4+6u^5` ramps have C2 endpoint behavior. Release
  restores nominal ground speed while preserving accumulated ground-track lag;
  attempting to remove that lag in the 3 s exit would violate the acceleration
  gate. The 70% case peaks at **0.005452 rad/s²**, below **0.0075 rad/s²**.
- Quantitative validation: the 561 km nadir case gives nominal **7042.914 m/s**,
  achieved **2112.748 m/s**, ratio **0.299982**, maximum settled residual
  **4.8e-9 m/s**, and median pitch rate **-0.55809 deg/s**. Ground Lock drift is
  **2.1e-9 m**, speed below **3.1e-9 m/s**, and median pitch rate
  **-0.76909 deg/s**. All specified Phase 4 geometry gates pass.
- Roll composition: a programmed ±6 degree, 0.1 Hz Roll scan retains an exact
  **6.000 degree** peak and the current scan phase under 70% along-track slowdown;
  matrix-product composition and direct boresight projection are test-covered.
  Ground Lock correctly prioritizes its fixed center and emits
  `GROUND_LOCK_SUPPRESSES_FOOTPRINT_SCAN` for the incompatible Roll-center motion.
- Feasibility: `PASS`, `WARNING`, and `FAIL` distinguish clean, partial/conflicting,
  and invalid geometry. Invalid initial footprint, first-hit LOS failure, horizon
  miss and off-nadir excess are explicit events. This is geometry feasibility only;
  no actuator or reaction-wheel feasibility is claimed.
- Tests: 29 Phase 4 tests; **148** targeted Phase 1–4 tests pass. Full suite on
  Python 3.9.4 and 3.12.10: **334 passed, 2 skipped**. The skips remain optional
  PyVista-backend and STK-API checks. `ruff check src tests` passes.
- Known limitations: desired paths use sampled tangent integration and Phase 1's
  nominal PEF-as-ECEF fidelity; no IERS/leap-second corrections, terrain, target
  tracking, actuator limits or wheel dynamics. Retained post-window ground-track
  lag is physical state, not an attitude reset; a separately scheduled return slew
  would require later ADCS feasibility and is outside Phase 4.
- Files changed: `domain/{fmc,project,__init__}.py`,
  `pointing/{__init__,base,programmed_law,composer,fmc_law}.py`,
  `tests/unit/test_fmc_solver.py`, and this progress log.
- Next step: Phase 5 ADCS inverse dynamics, reaction-wheel allocation, saturation
  and feasibility margins. Stop here pending review.

## PHASES 2–4 COMPLETE

- Phase 2: `9fdc181` — orbit propagation with SGP4 and Keplerian fallback.
- Phase 3: `6a093b9` — sensor geometry and WGS84 footprint projection.
- Phase 4: `35144ad` — `feat(v4): add FMC pointing law and ground-motion control`.
- Regression state: **334 passed, 2 skipped** under both Python 3.9.4 and 3.12.10;
  **148** Phase 1–4 targeted tests pass under both; Ruff is clean.
- New dependencies across these phases: only `sgp4>=2.20,<3` (Python 3.9 lock:
  `sgp4==2.25`; Python 3.12 validation: 2.27).
- Scientific validation: authoritative Vallado SGP4 states, two-body invariants,
  UTC/common-timebase and frame handedness, WGS84 ray footprints and measured
  ground motion, active rotation composition, FMC speed/rate/acceleration gates,
  Ground Lock stationarity and structured failure paths are automated.
- Remaining scope: the exact fidelity limitations listed per phase remain. Phase 5
  is ADCS feasibility; target tracking remains explicitly future work. No merge or
  release has been performed.

## PHASE 5 COMPLETE — FMC / mission reaction-wheel feasibility

- Commit: `feat(v4): add FMC reaction-wheel feasibility analysis` (this enclosing
  commit's exact content-derived hash is supplied in the final handoff).
- Architecture: `AdcsKinematics` accepts Phase 4 SI body rates/accelerations and
  actual sensor off-nadir angles on the orbit timebase. `analyze_fmc_feasibility`
  calls the canonical `analyze_adcs`; `analyze_project_fmc` reads current project
  inertia, wheels and body limits. No second torque, allocation, H or RPM engine.
- Dynamics: `I alpha + omega cross (I omega)` and the existing additive disturbance
  load; conversions at the v3 degrees/SI boundary are explicit. Phase 4 SO(3)
  kinematics already include orbital transport. No Euler-rate differentiation.
- Wheels: four selectable presets (orthogonal, adjustable pyramid, tetrahedral,
  Custom N>=3), normalized live body axes, active column removal on failure,
  weighted minimum-norm `tau_body = -A tau_wheel`, rank/condition diagnostics.
  Pyramid default cant is 54.735610317 degrees FROM +Z. Cant edits preserve rotor
  capacities, allocation weights, initial RPM and disabled states. Legacy stored
  vectors remain authoritative Custom geometry.
- Authority: independent scalar rotor bounds are enforced through A. Bounded LP
  gives pure +X/-X/+Y/-Y/+Z/-Z authority with zero transverse torque; the existing
  zonotope support envelope remains distinctly labelled. Expose the conservative
  pure-axis authority of the actual weighted allocator too. Analytical equal-wheel
  orthogonal and both isotropic four-wheel presets match T and 4T/sqrt(3).
- Wheel states: reuse trapezoidal integration on actual nonuniform times, signed
  initial RPM-derived H, signed output RPM and configured desaturation. Per-wheel
  peaks, usages, minimum margins and signed RPM extrema are available in the
  canonical AdcsSolution summary. Momentum never resets at FMC activation.
- Feasibility: separate Geometry, ADCS and combined FMC PASS/WARNING/FAIL. Mission
  saturation is always FAIL even when the legacy display policy is non-strict;
  the project is not mutated. Configured body rate/acceleration/jerk limits also
  apply. Rank<3 produces CONTROLLABILITY_LOSS. Limiting constraints include wheel,
  quantity, units, peak, limit, usage, margin and occurrence time.
- s_max: bounded real-pipeline search, default margin 15%, resolution 0.01, at most
  128 full evaluations. A descending grid avoids assuming global monotonicity.
  Optional bisection checks five probes and subsequent brackets under an explicit
  caller monotonicity assumption (24 iterations maximum); any detected reversal
  or LOS discontinuity switches to grid. Nominal infeasibility, geometry failure,
  loss of control, full-slowdown success and budget exhaustion are structured.
  Requested FMC remains unchanged; exact Ground Lock is evaluated independently
  of Slowdown(s=1), following the Phase 4 acquisition contract.
- Acceptance (561 km SSO, ±6 degree Roll at 0.1 Hz, 70% slowdown, I=diag(4,5,3)):
  achieved along speed **2112.695 m/s**, peak body torque **0.165149 Nm**, peak wheel
  torque **0.0839013 Nm**. The same geometry is PASS with either wheel sizing.
  Four 0.05 Nm wheels give **167.803% usage / ADCS FAIL / FMC FAIL**; four 0.3 Nm
  wheels give **27.967% usage / ADCS PASS / FMC PASS**, with 72.033% torque margin.
  The limiting result is RW-2 torque at t=50 s; the full mission, including retained
  post-window motion, is analyzed. The Doc 18 forced small-wheel PASS is explicitly
  rejected for the physical reason recorded in P5-04.
- Ground Lock: exact Phase 4 geometry, residual below **4.2e-9 m/s**, peak wheel
  torque **0.0412968 Nm**. The 0.001 Nm/1 Nm wheel pair correctly fails/passes
  actuator feasibility without altering the requested pointing law.
- Search acceptance: a real-pipeline torque boundary calibrated at s=0.55 gives
  **s_max=0.546875**, bracket **[0.546875, 0.5546875]**, **12 evaluations** and
  **84.517% usage**, meeting the 15% target margin. Additional tests cover biased
  initial RPM causing nonmonotonic usage, geometry-limited grid fallback, full
  s=1 success, nominal infeasibility and hard iteration/evaluation budgets.
- Validation: **34 new tests** (including 2 GUI tests); **58 targeted Phase 5 plus
  existing ADCS tests pass** in each environment. Full suite: **368 passed,
  2 skipped** under **Python 3.9.4** and **Python 3.12.10**. Skips remain optional
  PyVista-backend and STK-API checks; existing third-party warnings remain.
  `ruff check src tests` (pinned Ruff 0.12.12) and `compileall -q src` pass.
  The existing v3 suite and an explicit nonzero-motion adapter equivalence test pass.
- UI: wheel presets, cant editor, live rank/condition/authority and failure editing
  use the existing invalidation and recalculation signals. Main-window tests verify
  recomputation after cant and failure changes. FMC result/search models are ready
  for UI consumption; no existing FMC placeholder panel was present to wire.
- Limitations: selected preliminary rigid torque omits wheel-momentum gyroscopic
  feedback (P5-01); weighted minimum-norm allocation does not optimize a bounded
  nullspace distribution. Grid search can miss feasible islands narrower than its
  resolution; sampled monotonic checks do not prove global monotonicity. The full
  v4 mission orchestration and presentation remain future phases. No new dependency.
- Files: `adcs/{allocation,analysis,config,validation,wheel,wheel_config}.py`, new
  `adcs/{kinematics_input,feasibility,optimizer}.py`, `ui/{wheel_panel,adcs_panel}.py`,
  `tests/unit/{test_wheel_presets,test_adcs_feasibility}.py`,
  `tests/test_wheel_presets_gui.py`, this progress log and `wiki/09_reaction_wheels.md`.
- Next phase: **Phase 6 — Data Models & Unified Mission Pipeline**, including the
  mission orchestrator and project migration. Stopped after Phase 5 for review;
  no merge, release or Phase 6 implementation.

## PHASE 6 COMPLETE — data models and unified mission pipeline

- Commit: `feat(v4): add unified mission analysis pipeline` (this enclosing
  commit's content-derived hash is supplied in the final handoff).
- Entry point: `solve_mission(project, request_context=None) -> MissionSolution`
  is pure core computation with no QWidget, plotting, PyVista, STK or network
  dependency. `MissionPipeline` snapshots the project and executes each domain
  once; normal solves never invoke the iterative `s_max` trade study.
- Data model: `MissionSolution` owns the canonical time, programmed attitude,
  orbit, final physical attitude/kinematics, final mission geometry, the original
  `FMCResult`, canonical `AdcsSolution`, `FMCFeasibilityResult`, three independent
  feasibility statuses, events, warnings/errors, invariant checks and derived
  summary metrics. Domain objects and large arrays are referenced rather than
  duplicated; published programmed/final arrays are read-only.
- Canonical timebase: the existing timeline engine builds one inclusive array and
  now correctly accumulates internally discovered maneuver boundaries even when
  FMC boundaries were supplied. Orbit, frames, nominal/final geometry, final SO(3)
  kinematics, ADCS and every wheel history are required to match it exactly.
  Non-grid FMC start, ramp and end instants are test-covered sample-for-sample.
- Feed-forward stages: project snapshot -> time/programmed attitude -> one orbit
  propagation -> Programmed Body-to-VVLH -> nominal sensor geometry -> existing
  `FMCLaw` correction/final attitude/final geometry -> existing ADCS adapter ->
  mission summary. `FMCLaw` continues to own the explicit nominal/final two-stage
  sensor solve, so no circular dependency or duplicated WGS84/FMC implementation.
- Final-attitude contract: all downstream mission products use FMC's final
  Body-to-VVLH matrices and physical Body-to-TEME SO(3) rate/acceleration. The
  solution also exposes scalar-last XYZW final quaternions. Programmed attitude
  and nominal geometry remain separately accessible and are never overwritten.
- Validity policy: invalid footprint centers are NaN behind `valid_center`; valid
  centers must be finite. `MissionSolution` checks N, all declared shapes, exact
  time equality, geometry/orbit and feasibility/ADCS object ownership, rotations,
  quaternion norms and wheel dimensions. NaN geometry never enters ADCS body
  kinematics. Internal invariant violations raise `MissionInvariantError`.
- Status/events: expected malformed input or propagation/configuration failure
  returns `PARTIAL_ERROR` with typed domain/severity/code/message/time/index events.
  Successful computation remains `COMPLETE` even when physical Geometry, ADCS or
  combined FMC status is FAIL. Disabled legacy work returns `DISABLED`. Existing
  attitude, geometry and actuator events are normalized into ATTITUDE, FMC,
  ADCS/ACTUATOR categories without discarding original codes.
- Revision safety: absent a caller revision, the canonical serialized project
  produces a deterministic SHA-256 revision/configuration digest. Optional plain
  revision and solve-request IDs pass through the result, and `belongs_to()` lets
  a future GUI worker reject stale output without any Qt dependency.
- Schema/migration: native project files now carry integer `version: 4` plus
  `schema_version: 4.0.0` and explicit `mission_geometry.enabled`. Migration copies
  rather than mutates input, accepts native v1/v2/v3/v4, and never injects orbit,
  sensor or FMC into legacy files. Disabled projects reproduce legacy attitude
  arrays bit-for-bit and do not acquire FMC boundary samples.
- Persistence: both orbit types, rectangular/conical sensor and mounting offsets,
  FMC OFF/Slowdown/Ground Lock, mission enable state and all four RW geometries
  round-trip. Preset type, normalized axes, per-wheel limits/weight, failure state,
  signed initial RPM and pyramid cant are retained. The cant remains exactly
  **54.735610317 degrees from body +Z** by default; a tested custom 61.25 degree
  value reloads with the same convention and capabilities.
- Acceptance: one call for 561 km Kepler, rectangular sensor, Roll +/-6 degrees,
  70% FMC and four-wheel 54.7356-degree pyramid produces all requested products.
  Achieved along speed is **2112.694766 m/s**, achieved slowdown **0.700017851**,
  peak body torque **0.165149063 Nm**, final Roll peak **6.000 degrees** and the
  limiting constraint is RW-2 Torque at 50 s. Four 0.05 Nm wheels give Geometry
  PASS / ADCS FAIL / FMC FAIL at **167.803%**; 0.3 Nm wheels give all PASS at
  **27.967%**. Ground Lock achieved speed is **8.15e-10 m/s** with residual
  **2.96e-9 m/s**. Rank loss and no-footprint paths are structured failures.
- Numerical regressions: pipeline tests exercise Kepler and SGP4, WGS84 footprint
  masks, Roll/FMC composition, Ground Lock, rigid torque/allocation and wheel
  histories through the unchanged Phase 1-5 engines. The separate trade study,
  fed by unified solution components, retains **s_max=0.546875**, **12 evaluations**
  and **84.517%** boundary torque usage for the calibrated 15% margin case.
- Tests: **22 new Phase 6 tests**. The integration/schema files plus directly
  affected FMC, ADCS, serializer and timeline suites give **94 passed**. Full suite:
  **390 passed, 2 skipped** under Python **3.9.4** and **3.12.10**. The skips remain
  optional PyVista-backend and STK-API checks; only the existing third-party
  warnings remain. `ruff check src tests` and `compileall -q src` pass on both.
- Files: new `domain/{mission,project_migration}.py`, new
  `pipeline/{__init__,mission_pipeline}.py`, updated
  `domain/{project,__init__}.py` and `engine/timeline.py`, new
  `tests/integration/test_mission_pipeline.py`, new
  `tests/unit/test_project_migration_v4.py`, this progress log and
  `wiki/09_reaction_wheels.md`.
- Limitations: Phase 7 must connect GUI workers/state to `MissionSolution`, add the
  mission panels and 2D/3D presentation, and decide final-attitude export UX.
  Configuration digesting does not hash the contents of an external Custom CSV
  referenced by path. Phase 1-5 fidelity limitations remain unchanged; no target
  tracking, optimization/Monte-Carlo rewrite, STK dependency or automatic `s_max`.
- Next phase: **Phase 7 — GUI Panels, 2D Basemap & 3D Frustum**. Stopped after
  Phase 6 for review; no merge, release or Phase 7 implementation.

## PHASE 7 COMPLETE — mission GUI, offline 2D map and 3D mission view

- Canonical GUI boundary: `CalculationTask` now invokes only
  `solve_mission(project, MissionRequestContext)` and publishes one revision-tagged
  `MissionSolution`. All widgets receive references to that result; legacy v3
  consumers use its `programmed_attitude` and `adcs` members without re-solving.
  `belongs_to(revision_id, request_id)` rejects stale worker completion.
- State machine: `NO_SOLUTION`, `CALCULATING`, `CURRENT`, `STALE` and `ERROR`
  remain authoritative. Calculating uses an indeterminate progress indicator;
  stale/calculating views retain and dim the previous result, while all export
  paths remain disabled until a current, valid revision exists.
- Inputs: new `OrbitPanel`, `SensorPanel` and `FMCPanel` edit the shared Project.
  Orbit supports validated TLE/SGP4 and guarded Keplerian elements plus six
  presets. Sensor supports rectangular/conical FOV and mounting pose. FMC keeps
  requested slowdown separate from an explicit background `s_max` search and
  requires a deliberate Apply action. Ground Lock is labelled as acquired-point
  lock, never target tracking.
- Presentation: `MissionPresentationModel` formats only `MissionSolution` metrics,
  including nominal/desired/achieved speed, residual, swath, slowdown and limiting
  constraint. Geometry, ADCS and combined FMC badges use the common green/amber/red
  tri-state palette. Basic summary and the four-domain Advanced navigation share
  the same Project object; mode and camera changes are non-physical.
- 2D view: `GroundTrackMapWidget` is a native Matplotlib equirectangular map with
  packaged Natural Earth 1:110m coastlines, no tile/network access, past/future
  tracks, SSP/course marker, instantaneous footprint, boresight intercept and
  three bounded swath-trail modes. Track crossings are interpolated at +/-180
  degrees and footprint polygons are clipped into map-safe pieces. Navigation is
  display-only and never increments solve requests.
- 3D view: `MissionViewer3D` retains the native PyVista/VTK backend and builds a
  WGS84 oblate ellipsoid, 30-degree grid/equator, offline coastline drape, ECEF
  orbit, spacecraft, frustum and surface footprint. Static meshes are created on
  solution publication; playback calls `actor.SetUserMatrix()` and mutates
  preallocated PolyData points. Six camera presets and layer visibility controls
  are view-only. Off-Earth frusta truncate and turn amber.
- Synchronization: one `PlaybackController.time_changed` signal drives map,
  viewer, plots, timeline, MET and UTC/latitude/longitude/altitude telemetry.
  The timeline has an independent cyan FMC lane with hatched quintic ramps.
  Plots include mission ground speed, effective slowdown and wheel torque pages.
- Offline/help assets: `resources/basemap/coastlines_110m.npz` is packaged, with a
  reproducible Natural Earth GeoJSON conversion script. ORB01–ORB08,
  SEN01–SEN06 and FMC01–FMC08 are registered in the centralized help catalog.
- Automated validation: **18 new Phase 7 GUI/unit tests** cover formatting,
  revision identity, panels, TLE checksums, requested-vs-s_max behavior,
  antimeridian track/polygon handling, offline coastlines, shared cursor/state,
  non-physical navigation, FMC timeline rendering, responsive sizes and VTK user
  transforms. Full suite: **408 passed, 2 skipped** on both Python **3.9.4** and
  **3.12.10**.
- Manual status: the six interactive workflows remain an operator acceptance
  activity. Headless tests exercise their data/state paths, but no claim is made
  here for observed GPU frame rate, ten-minute memory stability or visual quality
  on a physical display.
- Scope: no target/AOI tracking, new propagation, ray tracing, FMC law or ADCS
  solver was added to UI code. No merge or release was performed.

## PHASE 8 IMPLEMENTED — STK export v4 and acceptance verification

- Dual export: `write_attitude_file()` remains compatible with the legacy
  programmed-attitude path. `write_mission_attitude_file()` exports
  `MissionSolution.final_attitude` for VVLH, converts the stored Body-to-VVLH
  quaternion to STK reference-to-body exactly once, preserves scalar-last order,
  unwraps signs, and applies the same Lagrange/header/time/norm guards.
- Export UX: `PreExportDialog` defaults to Programmed Attitude and enables Final
  Attitude only for a current mission result in VVLH. Selection revalidates the
  chosen time/quaternion arrays, shows FMC status, and displays a prominent
  double-FMC warning. MainWindow dispatches to the selected writer while legacy
  and geometry-disabled projects retain their original behavior.
- External CSV mitigation: project saves record `mtime_ns` and byte length for
  Custom CSV inputs. Load detects changed or missing files, records an explicit
  warning, leaves the GUI stale/export-disabled, and requires deliberate
  recalculation. This is the approved v4.0 metadata warning, not content hashing
  or an embedded-data portability claim.
- Acceptance automation: deterministic tests cover the 561 km nadir baseline,
  70% FMC roll scenario, Ground Lock, both STK export variants, v1/v2/v3
  migration, quaternion convention/norm/time integrity, the export dialog and
  CSV metadata warnings.
- Scenario results: Scenario 1 and Scenario 3 meet their quantitative geometry,
  speed, drift, pitch-rate and torque gates. Scenario 4 passes the offline STK 13
  parser/header, uniform time, monotonicity and unit-quaternion checks for both
  modes. Scenario 5 migration and the complete regression suite pass.
- Scenario 2 formal disposition: the original acceptance text expected the 0.050
  N·m wheels to be feasible, but that expectation is inconsistent with the
  unchanged validated dynamics. Scenario 2A is now explicitly **software
  verification PASS / mission feasibility FAIL**: geometry and FMC kinematics
  pass, the solve completes deterministically, and it correctly reports RW-2 at
  **0.083901 N·m**, **167.803%** usage and combined FAIL. Scenario 2B changes only
  the wheel limit to 0.300 N·m and gives Geometry/ADCS/FMC PASS at **27.967%**
  usage with identical geometry. The ambiguity is resolved without summing
  per-axis wheel ratings, weakening the solver or tuning scientific inputs.
- Validation: **20 new Phase 8 tests**; full suite **428 passed, 2 skipped** on
  Python **3.9.4** and **3.12.10**. Ruff, compileall and strict MkDocs results are
  recorded in the Phase 8 acceptance report.
- Manual evidence: the live STK Python API/import test remains skipped because STK
  is not installed. Physical-display GPU performance, ten-minute leak testing and
  subjective visual workflows remain unclaimed operator evidence. Exact operator
  procedures are recorded in `39_physical_gui_validation.md` and
  `40_stk13_native_validation.md`; neither checklist is pre-marked as passing.
- Release status: **NOT READY**. Automated implementation and Scenario 2 software
  acceptance are complete. Only physical GUI/display/GPU validation and native
  STK 13 import/playback evidence remain blocking. No merge, tag or release was
  made.

## GUI REDESIGN COMPLETE — workflow shell and visualization recovery

- Replaced the competing setup/results tabs and always-on auxiliary 3D pane with
  a hierarchical PROJECT / SPACECRAFT / OPERATIONS / ANALYSIS / OUTPUT tree and a
  single focused workspace. Global toolbar actions are New, Open, Save,
  Calculate and Export.
- Orbit is directly reachable in Basic mode. TLE/SGP4 now exposes two obvious
  lines, Validate, file loading and structured parsed metadata; Kepler elements
  are mutually exclusive with TLE fields.
- Basic and Advanced use the same widgets and Project object. Advanced disclosure
  covers mission/STK detail, sensor mounting, FMC timing/constraints, reaction
  wheels and detailed ADCS. The one boresight editor was moved, not copied.
- Ground Map now draws orbit data even when a footprint is unavailable and has
  explicit no-solution, footprint and coastline diagnostics. Coastlines, canonical
  track, current SSP and footprint were visually confirmed in an offscreen
  1920x1080 capture. Antimeridian logic is unchanged.
- Mission 3D is a named full workspace with one compact camera selector and an
  explicit renderer diagnostic contract. Existing WGS84/orbit/satellite/frustum/
  footprint actors and efficient dynamic updates remain native PyVista/VTK.
- The responsive shell uses splitters, scrollable bounded-width forms, an
  expanding visualization workspace, compact breakpoints and persisted splitter
  state. Automated sizes cover 1366x768, 1600x900 and 1920x1080.
- The one PlaybackController still drives plots, timeline, map, 3D and telemetry.
  View-only actions do not solve. The MissionSolution and state-machine boundary
  remains intact; no scientific engine or acceptance criterion changed.
- Detailed findings, architecture, tests and honest native-GPU limitations are in
  `gui_redesign_report.md`. No merge, release or tag was performed.
