# v4 implementation progress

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

- Commit: `feat(v4): add orbit propagation with SGP4 and Keplerian fallback`
  (the exact immutable hash is recorded in the following phase entry and final
  handoff because a Git commit cannot contain its own hash).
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
