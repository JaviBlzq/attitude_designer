# 17 — Risk Analysis & Edge-Case Mitigation Strategies

## 1. Overview & Risk Assessment Matrix

The addition of 3D orbital propagation, WGS84 ellipsoidal geometry, and dynamic Forward Motion Compensation (FMC) introduces numerical edge cases, physical actuator saturation limits, and UI concurrency challenges.

| Risk ID | Category | Risk Description | Severity | Likelihood | Mitigation Strategy |
|:---|:---|:---|:---|:---|:---|
| **R-01** | Geometry | Horizon Grazing & Earth Limb Ray Misses | High | High | Discriminant check $\Delta < 0$, $B \ge 0$, and $d \le 0$; safe `None` return; horizon clipping. |
| **R-02** | Cartography | Antimeridian ($\pm 180^\circ$) Map Wrapping Streaks | Medium | High | Segment and polygon splitting at $\pm 180^\circ$ meridian. |
| **R-03** | Geodesy | Polar Singularities ($p \to 0$ at geographic poles) | Medium | Low | Dedicated polar branch in Bowring's geodetic algorithm. |
| **R-04** | Astrodynamics| SGP4 Low-Altitude Orbital Decay & NaNs | High | Low | Catch SGP4 error codes; truncate ephemeris gracefully at decay epoch. |
| **R-05** | ADCS | Infinite Acceleration Discontinuities at FMC Entry | Critical | High | Quintic S-curve ramp blending ($t_{\text{ramp}} \ge 1.0\text{ s}$); smooth $C^2$ continuity. |
| **R-06** | ADCS | Reaction Wheel Momentum Saturation during Long Dwells | High | Medium | Bisection search for maximum feasible slowdown $s_{\max}$; visual warning badges. |
| **R-07** | Numerics | High-Rate Kinematic Aliasing with Coarse Step Sizes | Medium | Medium | Automated timeline sub-sampling during FMC windows ($\Delta t \le 0.1\text{ s}$). |
| **R-08** | Performance | GUI Thread Stuttering during 3D/2D Playback | Medium | Low | Background QThread solving; QTimer throttled rendering (30/60 FPS). |

---

## 2. In-Depth Analysis of Critical Failure Modes

### 2.1 R-01: Horizon Grazing & Off-Earth Boresight Pointing
- **Failure Mode**: When the satellite rolls or pitches at steep angles (e.g. $>30^\circ$ off-nadir), the optical boresight or FOV boundary rays graze the horizon or point into space. In the quadratic solver $Ad^2 + Bd + C = 0$:
  $$\Delta = B^2 - 4AC < 0 \implies \sqrt{\Delta} \in \mathbb{C} \quad (\text{complex roots})$$
  Naive code calling `np.sqrt(discriminant)` emits `RuntimeWarning: invalid value encountered in sqrt` and generates `NaN` positions, crashing downstream transforms.
- **Robust Mitigation Algorithm**:
  ```python
  if B >= 0.0:
      return None  # Ray points away from Earth hemisphere
  discriminant = B**2 - 4.0 * A * C
  if discriminant < 0.0:
      return None  # Ray misses Earth limb completely
  d = (-B - np.sqrt(discriminant)) / (2.0 * A)
  if d <= 0.0:
      return None  # Intercept is behind sensor
  ```
  The UI displays an orange warning badge: `"FOV partially intersects horizon"` and renders only the valid ground footprint portion.

### 2.2 R-02: Antimeridian Dateline Wrap ($\pm 180^\circ$)
- **Failure Mode**: When ground tracks or footprints cross the Pacific International Date Line, raw longitudes transition from $+179.9^\circ$ to $-179.9^\circ$. Connecting these points with standard line collection draws horizontal lines spanning the entire $360^\circ$ map width.
- **Robust Mitigation Algorithm**:
  - Check delta longitude: $|\Delta \lambda| > 180^\circ$.
  - Compute exact latitude of intersection with $\lambda = \pm 180^\circ$.
  - Terminate the current polyline segment at $(\phi_{\text{cross}}, +180^\circ)$ and start a new polyline segment at $(\phi_{\text{cross}}, -180^\circ)$.

### 2.3 R-03: Polar Coordinate Singularity ($p = \sqrt{x^2 + y^2} \to 0$)
- **Failure Mode**: In near-polar Sun-synchronous orbits (inclination $97.6^\circ$), the satellite passes directly over the polar regions. At the geographic poles, $x \to 0, y \to 0$, causing:
  $$\lambda = \text{atan2}(0, 0) \quad (\text{undefined})$$
  $$\frac{p}{\cos\phi} \to \frac{0}{0} \quad (\text{numerical indeterminate})$$
- **Robust Mitigation**:
  In `ecef_to_geodetic()`:
  ```python
  if p < 1e-6:
      lat = np.pi / 2.0 if z >= 0 else -np.pi / 2.0
      lon = 0.0
      alt = abs(z) - WGS84_B
      return lat, lon, alt
  ```

### 2.4 R-04: SGP4 Low-Altitude Decay & Singularity
- **Failure Mode**: If a user enters a TLE of a rapidly decaying satellite or an orbit with perigee inside the atmosphere ($h < 120\text{ km}$), SGP4's drag model encounters exponential density rise, throwing error codes (e.g. Error 6: `decay condition`).
- **Robust Mitigation**:
  - The SGP4 wrapper inspects `satellite.error`:
    ```python
    if sat.error != 0:
        logger.warning(f"SGP4 propagation halted at t={t_rel}s: {sat.error_message}")
        # Truncate ephemeris safely up to last valid epoch
        return ephemeris[:valid_count]
    ```

### 2.5 R-05 & R-06: FMC Actuator Discontinuity & Saturation
- **Failure Mode**:
  - Instantaneous FMC activation creates step change in $\dot{\theta} \implies \ddot{\theta} = \infty \implies$ torque saturation.
  - Excessive FMC duration accumulates momentum $H_w \approx I_{yy} \dot{\theta} \Delta t \implies$ wheel speed saturation.
- **Robust Mitigation**:
  1. Quintic $C^2$ continuous S-curve ramp blending strictly enforced at entry and exit.
  2. Automated 1D bisection solver to compute and recommend $s_{\max}$.
  3. Visual warning badge indicating saturation risks before user initiates STK `.a` export.

