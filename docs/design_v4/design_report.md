# Design & Engineering Synthesis Report: STK Attitude Designer v4.0

**Document Reference**: `docs/design_v4/design_report.md`  
**Authors**: Senior Space Mission Analysis Engineer, ADCS/GNC Systems Engineer, Scientific Software Architect, Technical Researcher  
**Status**: APPROVED & COMPLETE FOR CODEX IMPLEMENTATION  
**Target Release**: Version 4.0.0  

---

## Executive Summary

`STK Attitude Designer v4.0` marks a transformative architectural leap for the application. The system transitions from being a specialized STK 13 attitude profile generator into an autonomous, self-contained preliminary **Space Mission Geometry + Attitude + ADCS + Sensor Analysis Tool**.

The software now independently computes 3D orbital mechanics, projects optical payloads onto an oblate WGS84 Earth ellipsoid, visualizes instantaneous coverage footprints and 2D ground tracks, models dynamic **Forward Motion Compensation (FMC)** across three distinct operational modes, validates attitude trajectories against non-linear reaction wheel dynamics, and exports certified STK 13 `.a` files.

This report synthesizes the 20 technical specifications authored in `docs/design_v4/` and provides rigorous, formal answers to the 21 foundational architectural questions governing the v4.0 design.

---

## Formal Answers to the 21 Key Architectural Questions

### 1. What is the exact mathematical formulation of the Earth model?
The Earth is modeled as the standard **WGS84 oblate reference ellipsoid** (NGA.STND.0036_1.0.0_WGS84):
$$\frac{x^2 + y^2}{a^2} + \frac{z^2}{b^2} = 1$$
- Equatorial semi-major axis: $a = 6378137.0\text{ m}$
- Reciprocal flattening: $1/f = 298.257223563$
- Polar semi-minor axis: $b = a(1 - f) = 6356752.314245179\text{ m}$
- First eccentricity squared: $e^2 = 2f - f^2 \approx 6.69437999014 \times 10^{-3}$
- Second eccentricity squared: $e'^2 = \frac{a^2 - b^2}{b^2} \approx 6.73949674228 \times 10^{-3}$
- Earth nominal rotation rate: $\omega_\oplus = 7.2921150 \times 10^{-5}\text{ rad/s}$
- Geocentric gravitational parameter: $\mu_\oplus = 3.986004418 \times 10^{14}\text{ m}^3/\text{s}^2$

Spherical approximations are completely eliminated from the core geometry engine.

---

### 2. How is the closed-form ray-ellipsoid intersection derived?
Given spacecraft position $\mathbf{s} = [s_x, s_y, s_z]^T$ in ECEF ($C > 0$ outside Earth) and unit line-of-sight vector $\hat{\mathbf{u}} = [u_x, u_y, u_z]^T$, the ray is $\mathbf{r}(d) = \mathbf{s} + d\hat{\mathbf{u}}$ for distance $d > 0$. Substituting into the ellipsoid implicit equation yields the exact quadratic:
$$A d^2 + B d + C = 0$$
where:
$$A = \frac{u_x^2 + u_y^2}{a^2} + \frac{u_z^2}{b^2}, \quad B = 2\left(\frac{s_x u_x + s_y u_y}{a^2} + \frac{s_z u_z}{b^2}\right), \quad C = \frac{s_x^2 + s_y^2}{a^2} + \frac{s_z^2}{b^2} - 1.0$$
- **Discriminant**: $\Delta = B^2 - 4AC$.
- **Edge cases**:
  - If $B \ge 0$, the ray points away from the Earth $\implies$ returns `None`.
  - If $\Delta < 0$, the ray misses the Earth limb and looks into space $\implies$ returns `None`.
  - If $\Delta = 0$, the ray is tangent to the horizon.
  - If $\Delta > 0$, the forward entry intercept on the surface is:
    $$d = \frac{-B - \sqrt{\Delta}}{2A}$$
  - Ground point in ECEF: $\mathbf{p}_{\text{ground}} = \mathbf{s} + d \hat{\mathbf{u}}$.

---

### 3. How are Cartesian ECEF coordinates converted to Geodetic Latitude, Longitude, and Altitude?
Rather than relying on iterative loops or heavy GIS libraries, v4.0 implements **Bowring's closed-form algorithm** (Bowring 1976/1985), which provides sub-millimeter precision in a single step:
1. $\lambda = \operatorname{atan2}(y, x)$
2. $p = \sqrt{x^2 + y^2}$. If $p < 10^{-6}\text{ m}$ (polar singularity branch): $\lambda = 0, \phi = \frac{\pi}{2}\operatorname{sign}(z), h = |z| - b$.
3. Auxiliary angle: $\theta = \operatorname{atan2}(z \cdot a, \, p \cdot b)$
4. Geodetic latitude:
   $$\phi = \operatorname{atan2}\left( z + e'^2 b \sin^3\theta, \, p - e^2 a \cos^3\theta \right)$$
5. Prime vertical radius: $N(\phi) = \frac{a}{\sqrt{1 - e^2 \sin^2\phi}}$
6. Altitude above ellipsoid: $h = \frac{p}{\cos\phi} - N(\phi)$ for $|\phi| < 45^\circ$, or $h = \frac{z}{\sin\phi} - N(\phi)(1 - e^2)$ for $|\phi| \ge 45^\circ$.

---

### 4. What reference frames are defined and how do they interconnect?
Five primary right-handed coordinate systems form a clean transformation chain:
1. **TEME**: True Equator, Mean Equinox (SGP4 natural output).
2. **ECEF**: Earth-Centered, Earth-Fixed (WGS84 ellipsoidal geometry).
3. **VVLH**: Vehicle Velocity Local Horizontal (local orbital nadir-pointing frame).
4. **Body**: Spacecraft structural and principal inertia axes.
5. **Sensor**: Payload optical frame ($+Z_{\text{sensor}}$ = boresight).

$$\mathbf{r}_{\text{ECEF}} = \mathbf{r}_{\text{sat, ECEF}} + \mathbf{R}_{\text{VVLH}\to\text{ECEF}}(t) \, \mathbf{R}_{\text{body}\to\text{VVLH}}(t) \, \mathbf{R}_{\text{sensor}\to\text{body}} \, \hat{\mathbf{u}}_{\text{sensor}}$$

---

### 5. How is the VVLH Local Orbital Frame constructed and oriented?
Constructed via Gram-Schmidt orthogonalization from instantaneous ECEF state $(\mathbf{r}, \mathbf{v})$:
- $\hat{\mathbf{Z}}_{\text{VVLH}} = -\frac{\mathbf{r}}{\|\mathbf{r}\|}$ (Points directly to Earth center / Nadir).
- $\hat{\mathbf{Y}}_{\text{VVLH}} = \frac{\mathbf{v} \times \mathbf{r}}{\|\mathbf{v} \times \mathbf{r}\|}$ (Opposite to orbital angular momentum; points to starboard / right of velocity).
- $\hat{\mathbf{X}}_{\text{VVLH}} = \hat{\mathbf{Y}}_{\text{VVLH}} \times \hat{\mathbf{Z}}_{\text{VVLH}}$ (Points along instantaneous flight direction).
- **Physical Alignment**:
  - Body $+Z$ aligns with VVLH Nadir (optical payloads point down at Earth).
  - Body $+X$ aligns with VVLH Along-Track (Roll maneuvers tilt cross-track).
  - Body $+Y$ aligns with VVLH Cross-Track (Pitch maneuvers tilt along-track).

---

### 6. How is TEME transformed to ECEF?
SGP4 propagates in TEME. The rotation to ECEF is dominated by Greenwich Mean Sidereal Time $\theta_{\text{GMST}}$:
$$\mathbf{R}_{\text{TEME}\to\text{ECEF}}(t) = \mathbf{R}_z(\theta_{\text{GMST}}(t)) = \begin{bmatrix} \cos\theta_{\text{GMST}} & \sin\theta_{\text{GMST}} & 0 \\ -\sin\theta_{\text{GMST}} & \cos\theta_{\text{GMST}} & 0 \\ 0 & 0 & 1 \end{bmatrix}$$
Velocity incorporates the Earth rotation transport term:
$$\mathbf{v}_{\text{ECEF}}(t) = \mathbf{R}_z(\theta_{\text{GMST}}(t)) \, \mathbf{v}_{\text{TEME}}(t) - \boldsymbol{\omega}_\oplus \times \mathbf{r}_{\text{ECEF}}(t)$$
where $\boldsymbol{\omega}_\oplus = [0, 0, 7.2921150\times 10^{-5}]^T\text{ rad/s}$.

---

### 7. What orbit propagation engines are implemented?
- **Primary Engine: `SGP4Propagator`**: Uses Brandon Rhodes' `sgp4` library (wrapping Vallado's official C++ release). Propagates NORAD Two-Line Element (TLE) sets using WGS72 gravitational constants, accounting for $J_2, J_3, J_4$, atmospheric drag, and lunar/solar third-body perturbations.
- **Fallback Engine: `KeplerianPropagator`**: Pure Python two-body analytical propagator using Newton-Raphson solve of Kepler's equation for ideal mission design without TLE dependencies.
- **Mission Presets**: SSO 561 km (10:30 LTDN), SSO 705 km (Landsat/Sentinel), ISS 410 km, Starlink 550 km, Molniya, and GEO.

---

### 8. How are sensor geometries and fields of view modeled?
The sensor model supports:
- **Rectangular FOV**: Defined by across-track angle $\text{FOV}_x$ and along-track angle $\text{FOV}_y$. Generates central boresight $[0, 0, 1]^T$ and 4 corner unit rays $[\pm\tan(\text{FOV}_x/2), \pm\tan(\text{FOV}_y/2), 1]^T / \|\dots\|$.
- **Conical FOV**: Defined by half-cone angle $\gamma$. Generates $N$ perimeter rays $[\sin\gamma \cos\alpha_k, \sin\gamma \sin\alpha_k, \cos\gamma]^T$.
- **Mounting Transformations**: Arbitrary installation Euler angles $(\alpha_x, \alpha_y, \alpha_z)$ and body translation offsets $(d_x, d_y, d_z)$.

---

### 9. How is the ground footprint polygon projected onto WGS84?
Each sensor ray (boresight and perimeter) is transformed into ECEF coordinates at time $t$ and intersected with the WGS84 ellipsoid via the quadratic solver. The resulting surface intercepts form a closed polygon on the curved Earth surface, enabling exact calculation of:
- Across-track swath width (arc length between left and right boundary rays).
- Along-track footprint length (arc length between forward and aft boundary rays).
- Local ground incidence angle and surface normal.

---

### 10. Why is Forward Motion Compensation (FMC) needed and what are its modes?
In high-resolution optical Earth Observation, orbital ground track velocity is $\approx 7.0\text{ km/s}$, limiting pixel integration time to tens of microseconds. To increase photon collection and Signal-to-Noise Ratio (SNR) without smearing, the satellite pitches backward during imaging.
v4.0 defines three explicit modes:
1. **`Off`**: Nominal orbital motion ($s = 0$).
2. **`Slowdown Factor`**: Footprint advances at fraction $(1 - s)$ of nominal velocity ($0 < s < 1$).
3. **`Ground Lock`**: Footprint holds stationary on the initial ground intercept ($s = 1.0$).

---

### 11. What is the unified FMC slowdown formula?
Let $\mathbf{p}_{\text{nom}}(\tau)$ be the nominal nadir/program ground curve on WGS84.
The desired ground intercept under FMC slowdown factor $s \in [0, 1]$ is:
$$\mathbf{p}_{\text{des}}(t) = \mathbf{p}_{\text{nom}}(\tau(t)) \quad \text{where} \quad \tau(t) = t_{\text{start}} + \int_{t_{\text{start}}}^t (1 - s_{\text{eff}}(t')) \, dt'$$
- When $s = 0$: $\tau(t) = t \implies \mathbf{p}_{\text{des}}(t) = \mathbf{p}_{\text{nom}}(t)$ (Nominal speed).
- When $s = 0.70$: $\tau(t)$ advances at $30\%$ rate $\implies v_{\text{des}} = 0.30 \times v_{\text{nom}}$ ($70\%$ ground speed reduction).
- When $s = 1.0$: $\tau(t) \equiv t_{\text{start}} \implies \mathbf{p}_{\text{des}}(t) \equiv \mathbf{p}_{\text{nom}}(t_{\text{start}}) = \text{const}$ (Ground Lock, $v_{\text{des}} = 0$).

---

### 12. Why is Ground Target Tracking classified as FUTURE WORK?
FMC Ground Lock ($s = 1.0$) locks onto the nadir intercept derived dynamically from the current orbit pass. In contrast, general **Ground Target Tracking** requires external target catalogs (cities, ground stations, custom lat/lon/alt), horizon-to-horizon access interval calculations, large multi-axis initial slew acquisitions, and catalog database UI. To protect the project schedule and avoid architecture bloat, Target Tracking is classified as **FUTURE WORK**. The `PointingLaw` abstraction designed in Doc 03 cleanly accommodates target tracking in v5.0 without rewriting the pipeline.

---

### 13. How are infinite angular acceleration discontinuities eliminated?
Abruptly starting FMC creates a step discontinuity in pitch rate $\Delta \dot{\theta} \approx 0.54^\circ/\text{s}$, causing infinite angular acceleration $\ddot{\theta} = \infty$ and immediate reaction wheel torque saturation.
v4.0 enforces a **quintic minimum-jerk S-curve transition ramp** ($t_{\text{ramp}} \ge 1.0\text{ s}$, default $3.0\text{ s}$):
$$\sigma(u) = 10u^3 - 15u^4 + 6u^5 \quad \text{where} \quad u = \frac{t - t_{\text{ramp\_start}}}{t_{\text{ramp}}}$$
This guarantees $C^2$ continuity: $\dot{\sigma}(0) = \dot{\sigma}(1) = 0$ and $\ddot{\sigma}(0) = \ddot{\sigma}(1) = 0$. Peak torque during entry ramp is limited to $\approx 30\text{ mN}\cdot\text{m}$, comfortably within reaction wheel limits.

---

### 14. How does the vector-based FMC pointing solver work?
1. Evaluates desired ground point $\mathbf{p}_{\text{des}}(t)$ on WGS84.
2. Constructs required line-of-sight unit vector in ECEF: $\hat{\mathbf{u}}_{\text{los, ECEF}}(t) = \frac{\mathbf{p}_{\text{des}}(t) - \mathbf{s}(t)}{\|\mathbf{p}_{\text{des}}(t) - \mathbf{s}(t)\|}$.
3. Transforms desired LOS into programmed body coordinates: $\hat{\mathbf{u}}_{\text{los, prog}} = \mathbf{R}_{\text{prog}} \mathbf{R}_{\text{ECEF}\to\text{VVLH}} \hat{\mathbf{u}}_{\text{los, ECEF}}$.
4. Computes minimal correction rotation $\mathbf{q}_{\text{fmc}}$ rotating nominal boresight $[0, 0, 1]^T$ into $\hat{\mathbf{u}}_{\text{los, prog}}$.

---

### 15. How are rotations composed and is user attitude preserved?
The total spacecraft body rotation relative to VVLH is composed as:
$$\mathbf{R}_{\text{final}}(t) = \mathbf{R}_{\text{fmc}}(t) \, \mathbf{R}_{\text{prog}}(t)$$
Because $\hat{\mathbf{u}}_{\text{los, prog}}$ is formulated in the tilted programmed frame, FMC pitch compensation is applied in the instantaneously rolled coordinates. For example, if the programmed attitude is a Roll pendulum scan $\phi(t) = \pm 6^\circ$, the roll oscillation is fully preserved while the footprint advances at reduced speed.

---

### 16. How are body angular velocities and accelerations extracted?
Finite differencing of Euler angles suffers from gimbal lock and angle wrapping. v4.0 extracts body kinematics directly from the $SO(3)$ rotation sequence using the **Lie algebra matrix logarithm**:
$$\Delta \mathbf{q}(t_k) = \mathbf{q}_{\text{final}}^{-1}(t_k) \otimes \mathbf{q}_{\text{final}}(t_{k+1})$$
$$\boldsymbol{\omega}_{\text{body}}(t_k) = \frac{\Delta \Phi}{\Delta t \cdot \sin(\Delta \Phi / 2)} [\Delta q_x, \Delta q_y, \Delta q_z]^T$$
Angular accelerations $\dot{\boldsymbol{\omega}}_{\text{body}}(t_k)$ are obtained using central differences across interior points.

---

### 17. How is ADCS actuator feasibility evaluated?
1. **Inverse Dynamics**: Evaluates required control torque using Euler's equations:
   $$\mathbf{T}_{\text{req}}(t) = \mathbf{I}_{\text{sat}} \dot{\boldsymbol{\omega}}(t) + \boldsymbol{\omega}(t) \times (\mathbf{I}_{\text{sat}} \boldsymbol{\omega}(t) + \mathbf{h}_w(t))$$
2. **Pseudo-Inverse Allocation**: Maps body torque onto $M$ reaction wheels using $\mathbf{A}^+ = \mathbf{A}^T(\mathbf{A}\mathbf{A}^T)^{-1}$.
3. **Momentum & Speed Integration**: Integrates individual wheel momentum $h_{w, j}(t)$ and rotor RPM.
4. **Margins**: Computes torque, momentum, and speed margins. Flags `FEASIBLE` ($\ge 20\%$), `MARGINAL` ($0-20\%$), or `INFEASIBLE` ($< 0\%$).
5. **Optimization**: 1D bisection search solves for the maximum feasible slowdown factor $s_{\max} \in [0, 1]$.

---

### 18. How are 3D space and 2D ground track visualized?
- **3D View (PyVista)**: Renders a textured WGS84 Earth ellipsoid, 3D orbit polyline in ECEF, satellite model, and a glowing translucent optical frustum projecting down to the ground footprint.
- **2D Map (Matplotlib)**: Global equirectangular map with offline Natural Earth vector coastlines (`coastlines_110m.npz`).
- **Dateline Crossing**: Detects $|\Delta \lambda| > 180^\circ$ and splits lines and polygons cleanly at $\pm 180^\circ$, eliminating horizontal cross-map streaks.

---

### 19. How are software domains organized and project files migrated?
- **7 Decoupled Domains**: Orbit, Geometry, Sensor, Attitude, FMC, ADCS, and Visualization communicate exclusively via typed dataclasses in a feed-forward sequence.
- **Migration Engine (`io/project_migration.py`)**: Automatically detects legacy schema versions (v1, v2, v3) in `.attproj.json` files and upgrades them to v4.0.0, injecting non-intrusive defaults (`fmc.enabled = False`) to guarantee 100% backward compatibility.

---

### 20. What is the dependency strategy and why were candidate libraries rejected?
To guarantee 100% offline autonomy and effortless installation on Windows/Linux:
- **Approved**: Only `sgp4>=2.20` is added to the repository.
- **Rejected**:
  - `astropy`: Tremendous size (>120 MB), heavy compilation, IERS data downloads.
  - `skyfield`: Requires JPL ephemeris downloads, fails in air-gapped environments.
  - `pyproj`: Heavy binary wheels (40 MB); Bowring in NumPy provides equal accuracy with zero overhead.
  - `cartopy`: Extremely brittle C-dependencies (GEOS, PROJ) on Windows.
  - `shapely`: Unnecessary for convex sensor footprint quad strips.

---

### 21. What concrete acceptance scenarios certify v4.0?
1. **Scenario 1 (Nominal Nadir SSO)**: Swath width $14.69 \pm 0.1\text{ km}$, ground speed $7.02 \pm 0.05\text{ km/s}$, torque $\approx 0\text{ N}\cdot\text{m}$.
2. **Scenario 2 (Roll Scan $\pm 6^\circ$ + FMC Slowdown 70%)**: Ground speed reduced to $2.10 \pm 0.05\text{ km/s}$ ($30\% \pm 1\%$), roll amplitude preserved at $6.0^\circ \pm 0.05^\circ$, peak torque during ramp $\le 35\text{ mN}\cdot\text{m} < 50\text{ mN}\cdot\text{m}$, status `FEASIBLE`.
3. **Scenario 3 (FMC Ground Lock $s = 1.0$)**: Ground intercept drift $< 0.10\text{ m}$ over $15\text{ s}$ dwell, speed $= 0.00\text{ m/s}$.
4. **Scenario 4 (STK 13 Export)**: Certified `.a` file syntax and normalized quaternions.
5. **Scenario 5 (Regression Suite)**: All 184 original unit and GUI tests PASS without failure.

---

## Conclusion & Readiness for Implementation

The architectural definition phase is 100% complete. Every formula, interface, and guardrail has been specified without ambiguity. The master implementation prompt in `docs/design_v4/20_codex_prompt.md` provides Codex with the complete blueprint to implement `STK Attitude Designer v4.0`.

