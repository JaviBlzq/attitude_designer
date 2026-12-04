# 08 — Forward Motion Compensation (FMC) Definition & Physics

## 1. Physical Motivation & Mission Context

In spaceborne Earth Observation (EO), high-resolution optical instruments (panchromatic, hyperspectral, and thermal infrared) require sufficient photon integration time to achieve acceptable Signal-to-Noise Ratio (SNR). 

In a typical Low Earth Orbit (LEO) at $561\text{ km}$ altitude:
- Orbital speed: $v_{\text{sat}} \approx 7.58\text{ km/s}$.
- Ground track speed: $v_{\text{ground}} \approx 7.02\text{ km/s}$.
- Ground Sample Distance (GSD): $0.5\text{ m} \implies$ dwell time per pixel is only:
  $$\Delta t_{\text{pixel}} = \frac{0.5\text{ m}}{7020\text{ m/s}} \approx 71\text{ microseconds}$$

To increase dwell time without saturating Time Delay Integration (TDI) stages or degrading spatial resolution, modern high-agility agile smallsats and EO missions (e.g., Pleiades, WorldView, SuperView) execute **Forward Motion Compensation (FMC)** (also known as Image Motion Compensation, IMC).

By pitching the spacecraft (or optical sensor) backwards during the imaging pass ($\dot{\theta}_{\text{pitch}} < 0$), the forward motion of the optical footprint across the Earth surface is slowed down or held stationary, multiplying integration time by $2\times$ to $10\times$ or more.

```
       Orbit Direction: +X_vvlh (Along-Track) ===>
       Satellite at t0: Sat(t0) ───\
                                    \
       Satellite at t1:     Sat(t1) ──\
                                       \
       Satellite at t2:          Sat(t2)─► Boresight pivots backward to slow down footprint
                                        /
                                       ▼
       Earth Surface: ─────────────────[ Footprint advances at (1 - s) * v_nom ]──────►
```

---

## 2. FMC Operating Modes

`STK Attitude Designer v4.0` formalizes FMC through a unified, physics-grounded formulation with three operational modes:

| Mode | Slowdown Parameter $s$ | Desired Ground Speed $v_{\text{des}}$ | Physical Meaning | Typical Application |
|:---|:---|:---|:---|:---|
| **Off** | $s = 0.0$ | $v_{\text{nom}}(t)$ | Nominal footprint motion. No compensation. | Standard pushbroom mapping, survey scans. |
| **Slowdown Factor** | $0.0 < s < 1.0$ | $(1 - s) \, v_{\text{nom}}(t)$ | Footprint advances at fraction $(1-s)$ of nominal speed. | High-resolution optical imaging, low-light passes, multi-spectral TDI integration. |
| **Ground Lock** | $s = 1.0$ | $0.0\text{ m/s}$ | Footprint holds stationary on the initial ground intercept. | Area framing cameras, stereo staring, video-from-space. |

### 2.1 The Slowdown Factor Formulation
Let $\mathbf{p}_{\text{nom}}(\tau)$ be the ground position of the sensor boresight on the WGS84 surface under the nominal programmed attitude (without FMC) at time $\tau$.

Under FMC with constant slowdown factor $s \in [0, 1]$, the desired ground point at time $t \ge t_0$ is defined along the nominal ground curve by the time-scaling:
$$\tau(t) = t_0 + (1 - s)(t - t_0)$$
$$\mathbf{p}_{\text{des}}(t) = \mathbf{p}_{\text{nom}}(\tau(t))$$

#### Verification of Boundary Cases:
1. **$s = 0$ (FMC Off)**:
   $$\tau(t) = t_0 + 1 \cdot (t - t_0) = t \implies \mathbf{p}_{\text{des}}(t) = \mathbf{p}_{\text{nom}}(t)$$
   The footprint moves identically to the nominal trajectory ($v_{\text{des}} = v_{\text{nom}}$).
2. **$s = 0.70$ (70% Slowdown)**:
   $$\tau(t) = t_0 + 0.30(t - t_0)$$
   In an interval of $\Delta t = 10\text{ s}$, the footprint advances along the ground track by only the distance nominally covered in $3\text{ s}$. The ground speed is exactly $30\%$ of nominal.
3. **$s = 1.0$ (Ground Lock)**:
   $$\tau(t) = t_0 + 0 \cdot (t - t_0) = t_0 \implies \mathbf{p}_{\text{des}}(t) = \mathbf{p}_{\text{nom}}(t_0) = \mathbf{p}_0 = \text{constant}$$
   The boresight remains locked to the fixed geographic coordinate $\mathbf{p}_0$ on the rotating Earth.

---

## 3. Scope Boundary: FMC vs Ground Target Pointing

To preserve rigorous architectural integrity and avoid feature creep, the distinction between FMC and General Target Tracking is formally specified:

| Characteristic | FMC Ground Lock ($s = 1.0$) [v4.0] | Ground Target Tracking [FUTURE WORK] |
|:---|:---|:---|
| **Origin of Point** | Derived dynamically from nominal nadir/program intercept at $t_0$. | Selected externally from catalog (city, ground station, custom lat/lon/alt). |
| **Pass Geometry** | Natural continuation of orbit pass; near-nadir dwell window. | General pointing from horizon-to-horizon (elevation mask $>10^\circ$). |
| **Attitude Continuity** | Begins seamlessly at nadir or current programmed attitude. | Requires large multi-axis initial acquisition slew to acquire target at rise. |
| **Composition** | Natural layer in feed-forward attitude composition pipeline. | Replaces programmed attitude entirely with guidance loop. |
| **Catalog Management** | None required (zero UI/DB overhead). | Target catalogs, access times, elevation filters, multi-target scheduling. |

> [!IMPORTANT]
> `STK Attitude Designer v4.0` implements FMC Slowdown Factor and FMC Ground Lock.
> General Target Tracking with target catalogs is classified as **FUTURE WORK** and is explicitly NOT implemented in v4.0. However, the `PointingLaw` abstraction designed in Doc 03 and Doc 09 cleanly accommodates future target-tracking laws without rewriting the pipeline.

---

## 4. Analytical Pitch Rate Approximation (First-Order Physics)

To provide instant UI feedback and sanity checking before running the full 3D vector solve, we derive the analytical first-order pitch rate for FMC.

For a circular orbit at altitude $h$ and orbital radius $r = R_\oplus + h$:
- Satellite angular velocity: $\omega_0 = \sqrt{\frac{\mu}{r^3}}$.
- Satellite horizontal speed: $v_{\text{sat}} = \omega_0 r$.
- Nominal ground speed at nadir: $v_{\text{ground, nom}} \approx v_{\text{sat}} \frac{R_\oplus}{r} - \omega_\oplus R_\oplus \cos(i)$.
- When pitching back by angle $\theta(t)$ (where $\theta = 0$ at nadir, $\theta > 0$ pitched forward, $\theta < 0$ pitched aft):
  $$\tan(-\theta) \approx \frac{x_{\text{ground}}}{h}$$
- Ground footprint position:
  $$x_{\text{ground}}(t) = v_{\text{sat}} t - h \tan(-\theta(t))$$
- Differentiating with respect to time:
  $$\dot{x}_{\text{ground}}(t) = v_{\text{sat}} + h \sec^2(\theta) \, \dot{\theta}(t)$$
- Setting $\dot{x}_{\text{ground}} = (1 - s) v_{\text{sat}}$:
  $$(1 - s) v_{\text{sat}} = v_{\text{sat}} + h \sec^2(\theta) \, \dot{\theta}(t)$$
  $$-s \, v_{\text{sat}} = h \sec^2(\theta) \, \dot{\theta}(t)$$
  $$\dot{\theta}_{\text{fmc}}(t) \approx -s \, \frac{v_{\text{sat}}}{h} \cos^2(\theta(t))$$

### Near Nadir ($\theta \approx 0, \cos\theta \approx 1$):
$$\dot{\theta}_{\text{fmc, nadir}} \approx -s \, \frac{v_{\text{sat}}}{h}$$

#### Numerical Example (SSO at $h = 561\text{ km}$):
- $r = 6378.137 + 561 = 6939.137\text{ km}$.
- $v_{\text{sat}} = \sqrt{\frac{398600.4418}{6939.137}} \approx 7.579\text{ km/s} = 7579\text{ m/s}$.
- $\frac{v_{\text{sat}}}{h} = \frac{7579}{561000} \approx 0.01351\text{ rad/s} \approx 0.774^\circ/\text{s}$.

For different slowdown factors:
- **$s = 0.30$ (30% slowdown)**: $\dot{\theta} \approx -0.30 \times 0.774^\circ/\text{s} = -0.232^\circ/\text{s}$.
- **$s = 0.70$ (70% slowdown)**: $\dot{\theta} \approx -0.70 \times 0.774^\circ/\text{s} = -0.542^\circ/\text{s}$.
- **$s = 1.00$ (Ground Lock)**: $\dot{\theta} \approx -1.00 \times 0.774^\circ/\text{s} = -0.774^\circ/\text{s}$.

*Note on Sign Convention*: In the satellite Body frame, pitching the boresight ($+Z_{\text{body}}$) toward the aft direction ($-X_{\text{body}}$) corresponds to a **negative pitch rate** about $+Y_{\text{body}}$ ($\dot{q} < 0$).

---

## 5. FMC Interval, Ramp Smoothing & Discontinuities

### 5.1 The Step Discontinuity Problem
If FMC begins instantaneously at $t_{\text{start}}$ with rate $\dot{\theta} = -0.54^\circ/\text{s}$ and ends instantaneously at $t_{\text{end}}$:
- Angular rate step: $\Delta \dot{\theta} = -0.54^\circ/\text{s} = -9.4\text{ mrad/s}$.
- At time step $\Delta t = 0.1\text{ s}$, finite difference acceleration is:
  $$\ddot{\theta} = \frac{\Delta \dot{\theta}}{\Delta t} = \frac{-9.4\times 10^{-3}}{0.1} = -0.094\text{ rad/s}^2$$
- For satellite inertia $I_{yy} = 5.0\text{ kg}\cdot\text{m}^2$, required torque is:
  $$T = I_{yy} \ddot{\theta} = 5.0 \times 0.094 = 0.47\text{ N}\cdot\text{m}$$
  This exceeds the capability of standard smallsat reaction wheels (typically $0.05 - 0.2\text{ N}\cdot\text{m}$) by $2\times$ to $10\times$!

### 5.2 Smooth S-Curve Ramp Blending
To eliminate infinite acceleration spikes and maintain realistic actuator demands, `STK Attitude Designer v4.0` implements a quintic (minimum-jerk) blending profile across a user-configurable transition time $t_{\text{ramp}}$ (default $t_{\text{ramp}} = 3.0\text{ s}$):

Let $u \in [0, 1]$ be normalized ramp progress $u = \frac{t - t_{\text{ramp\_start}}}{t_{\text{ramp}}}$.
The quintic blending polynomial $\sigma(u)$ satisfies zero velocity and zero acceleration at boundaries:
$$\sigma(u) = 10 u^3 - 15 u^4 + 6 u^5$$
$$\dot{\sigma}(u) = \frac{1}{t_{\text{ramp}}} \left( 30 u^2 - 60 u^3 + 30 u^4 \right)$$
$$\ddot{\sigma}(u) = \frac{1}{t_{\text{ramp}}^2} \left( 60 u - 180 u^2 + 120 u^3 \right)$$

The effective slowdown factor $s_{\text{eff}}(t)$ smoothly scales:
- **Entry Ramp ($t_{\text{start}} \le t < t_{\text{start}} + t_{\text{ramp}}$)**: $s_{\text{eff}}(t) = s \cdot \sigma\left(\frac{t - t_{\text{start}}}{t_{\text{ramp}}}\right)$
- **Active Hold ($t_{\text{start}} + t_{\text{ramp}} \le t \le t_{\text{end}} - t_{\text{ramp}}$)**: $s_{\text{eff}}(t) = s$
- **Exit Ramp ($t_{\text{end}} - t_{\text{ramp}} < t \le t_{\text{end}}$)**: $s_{\text{eff}}(t) = s \cdot \left[1.0 - \sigma\left(\frac{t - (t_{\text{end}} - t_{\text{ramp}})}{t_{\text{ramp}}}\right)\right]$
- **Outside Window**: $s_{\text{eff}}(t) = 0.0$

```
 Slowdown Factor s_eff(t)
       s ┌────────────────────────────────────────┐
         │.                                      .│
         │ .                                    . │
         │  .                                  .  │
         │   . (Quintic S-ramp)                 .  (Quintic S-ramp)
       0 ┴───┴──────────────────────────────────┴──┴────────► Time
          t_start                             t_end
          |<-t_ramp->|                      |<-t_ramp->|
```

Peak angular acceleration during ramp:
$$\ddot{\theta}_{\max} = \frac{1.875 \cdot s \cdot (v_{\text{sat}}/h)}{t_{\text{ramp}}}$$
For $s = 0.70$, $v/h = 0.0135\text{ rad/s}$, and $t_{\text{ramp}} = 3\text{ s}$:
$$\ddot{\theta}_{\max} \approx \frac{1.875 \times 0.70 \times 0.0135}{3} \approx 0.0059\text{ rad/s}^2 \approx 0.34^\circ/\text{s}^2$$
Required torque for $I_{yy} = 5.0\text{ kg}\cdot\text{m}^2$:
$$T_{\max} = 5.0 \times 0.0059 \approx 0.0295\text{ N}\cdot\text{m} = 29.5\text{ mN}\cdot\text{m}$$
This is comfortably within the linear torque capability of standard 50 mN·m reaction wheels!

---

## 6. Physical Constraints & Guardrails

1. **Maximum Off-Nadir Pitch Angle Limit**:
   During an extended FMC window, pitch angle increases continuously:
   $$\theta(t) \approx \int \dot{\theta}_{\text{fmc}} \, dt \approx -s \frac{v_{\text{sat}}}{h} \Delta t$$
   At $\Delta t = 40\text{ s}$ and $s = 0.70$, $\theta \approx -21.7^\circ$.
   Large off-nadir angles cause geometric distortion, atmospheric path lengthening, and eventually limb occlusion.
   The solver enforces a user-configurable limit $\theta_{\max}$ (default $30.0^\circ$):
   $$\text{If } |\theta(t)| > \theta_{\max} \implies \text{flag warning: } \text{"FMC exceeds maximum allowable off-nadir angle"}$$
2. **Maximum Wheel Saturation Window**:
   Maintaining a steady pitch rate accumulates angular momentum in the reaction wheels:
   $$H_w(t) \approx I_{yy} \dot{\theta} t$$
   At $\dot{\theta} = 0.54^\circ/\text{s} = 0.0094\text{ rad/s}$ and $I_{yy} = 5.0\text{ kg}\cdot\text{m}^2$, accumulated momentum after $30\text{ s}$ is:
   $$H_w = 5.0 \times 0.0094 \times 30 \approx 1.41\text{ N}\cdot\text{m}\cdot\text{s}$$
   If wheel momentum capacity is $1.0\text{ N}\cdot\text{m}\cdot\text{s}$, the wheels will saturate at $t \approx 21\text{ s}$.
   The feasibility engine (Doc 10) directly verifies this limit and computes the maximum feasible slowdown duration.

---

## 7. Verification Benchmarks

| Metric / Scenario | Setup | Theoretical Value | Acceptance Tolerance |
|:---|:---|:---|:---|
| **Nadir Pitch Rate ($s=1.0$)** | $h = 561\text{ km}$ circular, nadir lock | $\dot{\theta} = -0.774^\circ/\text{s}$ | $\pm 0.02^\circ/\text{s}$ |
| **Nadir Pitch Rate ($s=0.70$)** | $h = 561\text{ km}$ circular, 70% slowdown | $\dot{\theta} = -0.542^\circ/\text{s}$ | $\pm 0.015^\circ/\text{s}$ |
| **Ground Speed ($s=1.0$)** | Active FMC Ground Lock | $v_{\text{ground}} = 0.000\text{ m/s}$ | $< 0.05\text{ m/s}$ |
| **Ground Speed ($s=0.70$)** | Active FMC Slowdown | $v_{\text{ground}} = 0.30 \times v_{\text{ground, nom}}$ | $\pm 1\%$ of nominal |
| **Ramp Continuity** | $t_{\text{ramp}} = 3.0\text{ s}$ quintic ramp | Acceleration $\ddot{\theta}$ is continuous, no step jumps | $\max |\Delta \ddot{\theta}| < 10^{-6}$ |
| **Actuator Torque Check** | $s=0.70, t_{\text{ramp}}=3.0\text{ s}, I=5\text{ kg}\cdot\text{m}^2$ | Peak torque $T_{\max} \approx 29.5\text{ mN}\cdot\text{m}$ | $\pm 10\%$ |

