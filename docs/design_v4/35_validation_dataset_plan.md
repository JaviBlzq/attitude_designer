# 35 — Validation Dataset Plan
**Document ID**: DES-V4-35
**Status**: Pre-Phase 8 Systems Review
**Branch**: feature/v4-mission-geometry
**Baseline**: d11a3dc (Phase 6 complete) — 390 passed, 2 skipped

## Purpose

Define small, deterministic reference datasets for future validation of v4 computation modules. These datasets serve as regression fixtures and analytical truth sources.

Prioritize:
- Analytical cases with closed-form solutions
- Vallado reference cases
- Deterministic fixtures (no randomness)
- Small CSV fixtures (< 100 rows)

## Dataset Catalog

### VD-01: SGP4 Vanguard 1 Reference
- **Source**: AIAA-2006-6753 (Vallado et al.), `tcppver.out` official verification dataset
- **Content**: TLE lines for Vanguard 1, expected TEME position/velocity at epoch and +360 min
- **Already in use**: `test_orbit_propagation.py` uses this benchmark
- **Proposed file**: `tests/fixtures/sgp4_vanguard1.json`
- **Fields**: `tle_line1`, `tle_line2`, `time_minutes`, `r_teme_km`, `v_teme_km_s`
- **Tolerance**: Position < 0.01 m, velocity < 1e-5 m/s

### VD-02: Keplerian Circular Orbit
- **Source**: Analytical two-body mechanics
- **Content**: Circular equatorial orbit at h=561 km (a = 6939.137 km)
- **Truth values**:
  - Period T = 2π√(a³/μ) ≈ 5756.8 s
  - Velocity v = √(μ/a) ≈ 7580.7 m/s
  - Energy ε = -μ/(2a)
  - Angular momentum h = r×v
- **Conservation**: Δε/ε₀ < 1e-12, Δh/h₀ < 1e-12 over 5 orbits
- **Proposed file**: `tests/fixtures/kepler_circular_561km.json`
- **Fields**: `semi_major_axis_m`, `eccentricity`, `inclination_deg`, `raan_deg`, `arg_perigee_deg`, `mean_anomaly_deg`, `expected_period_s`, `expected_velocity_m_s`

### VD-03: Keplerian Eccentric Orbit
- **Source**: Analytical two-body mechanics
- **Content**: Eccentric orbit (e=0.3, a=8000 km)
- **Truth values**: Perigee/apogee radii, apsidal velocities from vis-viva
- **Conservation**: Energy and angular momentum preserved to 1e-12
- **Proposed file**: `tests/fixtures/kepler_eccentric.json`

### VD-04: WGS84 Canonical Geodetic Points
- **Source**: NGA WGS84 standard
- **Content**: 10 canonical geodetic coordinates with exact ECEF transformations
- **Points**: Equator 0°, Equator 90°E, North Pole, South Pole, 45°N 0°, Antipodal
- **Truth**: Exact ECEF coordinates from geodetic defining equations
- **Tolerance**: Roundtrip < 1 µm
- **Proposed file**: `tests/fixtures/wgs84_canonical_points.json`
- **Fields**: `lat_deg`, `lon_deg`, `alt_m`, `x_ecef_m`, `y_ecef_m`, `z_ecef_m`

### VD-05: GMST Reference Values
- **Source**: ERFA/SOFA liberfa `t_gmst82` test case
- **Content**: JD pairs with expected GMST in radians
- **Truth**: GMST at JD (2400000.5, 53736.0) = 1.754174981860675 rad
- **Additional**: J2000.0 GMST = 280.460618375°
- **Proposed file**: `tests/fixtures/gmst_erfa_reference.json`

### VD-06: Sensor Footprint at Nadir (561 km)
- **Source**: Analytical flat-Earth approximation + exact ellipsoidal computation
- **Content**: Rectangular pushbroom 1.5° × 0.5° at 561 km circular SSO, nadir pointing
- **Truth values**:
  - Cross-track swath width: 14.6879 km (exact: 14.69 ± 0.10 km)
  - Along-track length: 4.8957 km (exact: 4.90 ± 0.05 km)
  - Ground speed: 7042.9 m/s (7.02 ± 0.05 km/s)
- **Proposed file**: `tests/fixtures/footprint_nadir_561km.json`

### VD-07: FMC Slowdown 70% Reference
- **Source**: Phase 4 acceptance test (implementation_progress.md)
- **Content**: FMC with s=0.70, window [15, 45]s, ramp 3s, 561 km SSO
- **Truth values**:
  - Nominal speed: 7042.914 m/s
  - Achieved speed: 2112.748 m/s (ratio 0.299982)
  - Max settled velocity residual: 4.8e-9 m/s
  - Median pitch rate: -0.55809°/s
  - Peak ramp acceleration: 0.005452 rad/s²
- **Proposed file**: `tests/fixtures/fmc_slowdown_70pct.json`

### VD-08: FMC Ground Lock Reference
- **Source**: Phase 4 acceptance test
- **Content**: Ground Lock (s=1.0), window [10, 30]s, 561 km SSO
- **Truth values**:
  - Ground intercept drift: 2.1e-9 m
  - Residual speed: < 3.1e-9 m/s
  - Median pitch rate: -0.76909°/s
- **Proposed file**: `tests/fixtures/fmc_ground_lock.json`

### VD-09: RW Allocation Analytical Cases
- **Source**: Analytical pseudo-inverse for symmetric configurations
- **Content**: Pure-axis torque demands on orthogonal and pyramid wheel arrays
- **Truth values**:
  - Orthogonal 3-wheel: allocation = -T_req (identity)
  - Pyramid 4-wheel: allocation = -(3/4) W^T T_req, body authority = 4T_max/√3
  - Tetrahedral 4-wheel: WW^T = (4/3)I
- **Proposed file**: `tests/fixtures/rw_allocation_analytical.json`

### VD-10: s_max Search Calibration
- **Source**: Phase 5 acceptance test
- **Content**: s_max search with 15% margin target
- **Truth values**:
  - Converged s_max = 0.546875 in 12 evaluations
  - Usage at s_max: 84.517%
- **Proposed file**: `tests/fixtures/smax_calibration.json`

### VD-11: Full Pipeline End-to-End (SSO + FMC 70%)
- **Source**: Phase 6 pipeline acceptance test
- **Content**: Complete mission scenario (561 km Kepler, rectangular camera, Roll ±6°, 70% FMC, pyramid wheels)
- **Truth values**:
  - Achieved ground speed: 2112.694766 m/s (slowdown 0.70001785)
  - Peak body torque: 0.16514906 Nm
  - RW-2 usage at 50s: 167.803% (50 mNm) / 27.967% (300 mNm)
  - Ground Lock residual: 2.96e-9 m/s
- **Proposed file**: `tests/fixtures/pipeline_sso_fmc70.json`

## Implementation Notes

1. All fixtures should be JSON files with clear schema documentation
2. Each fixture includes metadata: source, version, date created, tolerance
3. No large datasets — each fixture < 100 rows of data
4. Fixtures are deterministic (no random seeds needed)
5. Existing tests already use many of these values inline; extracting to fixtures improves maintainability

## Priority

| Dataset | Priority | Already Used in Tests? |
|:---|:---|:---|
| VD-01 (SGP4 Vanguard) | High | Yes (inline values) |
| VD-04 (WGS84 canonical) | High | Yes (inline values) |
| VD-05 (GMST ERFA) | High | Yes (inline values) |
| VD-06 (Footprint nadir) | High | Yes (inline values) |
| VD-07 (FMC 70%) | High | Yes (inline values) |
| VD-02 (Kepler circular) | Medium | Yes (inline values) |
| VD-09 (RW allocation) | Medium | Yes (inline values) |
| VD-11 (Full pipeline) | Medium | Yes (inline values) |
| VD-03 (Kepler eccentric) | Low | Yes (inline values) |
| VD-08 (Ground Lock) | Low | Yes (inline values) |
| VD-10 (s_max) | Low | Yes (inline values) |

> [!NOTE]
> No validation data is generated in this document. This plan defines what datasets should be created for future test infrastructure improvement.
