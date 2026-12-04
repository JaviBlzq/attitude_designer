# 09 — FMC Vector Solver, Composition & Kinematic Rates

## 1. Overview & Objective

This document defines the mathematical solver for Forward Motion Compensation (FMC). Unlike heuristic approximations that assume a circular flat Earth and hardwire pitch angle to an ad-hoc function, this solver is a **rigorous 3D vector pointing law** that:
1. Intersects the nominal sensor line of sight with the WGS84 ellipsoid.
2. Computes the retarded ground intercept curve according to the slowdown factor $s(t)$.
3. Inverts the instantaneous line-of-sight vector in ECEF to determine the exact 3D correction rotation $\mathbf{R}_{\text{fmc}}(t)$.
4. Composes $\mathbf{R}_{\text{fmc}}(t)$ with the programmed attitude $\mathbf{R}_{\text{prog}}(t)$ without corrupting user roll/yaw commands.
5. Derives continuous body angular velocities $(p, q, r)$ and angular accelerations $(\dot{p}, \dot{q}, \dot{r})$ using the $SO(3)$ Lie algebra matrix logarithm and unit quaternion differentials.

---

## 2. Mathematical Formulation of FMC Pointing

```
      Satellite r_sat(t)
             │
             │ \ LOS unit vector u_los(t)
             │  \
             │   \
             ▼    ▼
          Nadir   Desired Ground Point p_des(t) on WGS84
```

### 2.1 Step 1: Nominal Ground Track Generation
First, propagate the nominal trajectory and programmed attitude $\mathbf{R}_{\text{prog}}(t)$ without FMC across the simulation timeline $t \in [0, T]$:
1. At each time step $t_k$, obtain spacecraft position $\mathbf{s}(t_k)$ and velocity $\mathbf{v}(t_k)$ in ECEF.
2. Compute nominal boresight unit vector in ECEF:
   $$\hat{\mathbf{u}}_{\text{nom, ECEF}}(t_k) = \mathbf{R}_{\text{vvlh} \to \text{ECEF}}(t_k) \, \mathbf{R}_{\text{prog}}^T(t_k) \, \hat{\mathbf{u}}_{\text{boresight}}$$
3. Intersect $\hat{\mathbf{u}}_{\text{nom, ECEF}}(t_k)$ with WGS84 ellipsoid via `intersect_ray_wgs84()`:
   $$\mathbf{p}_{\text{nom}}(t_k) \in \mathbb{R}^3 \quad (\text{Cartesian ECEF coordinates on surface})$$
   Record the discrete trajectory of nominal ground intercepts: $\mathcal{C}_{\text{nom}} = \{ (t_k, \mathbf{p}_{\text{nom}}(t_k)) \}_{k=0}^K$.

### 2.2 Step 2: Desired Ground Intercept Path $\mathbf{p}_{\text{des}}(t)$
Let $t_0$ be the start of the FMC active interval ($t_0 = t_{\text{start}}$).
The effective slowdown factor $s_{\text{eff}}(t) \in [0, 1]$ is computed via the quintic ramp profile (Doc 08):
$$s_{\text{eff}}(t) = \begin{cases}
0, & t < t_{\text{start}} \\
s \cdot \sigma\left(\frac{t - t_{\text{start}}}{t_{\text{ramp}}}\right), & t_{\text{start}} \le t < t_{\text{start}} + t_{\text{ramp}} \\
s, & t_{\text{start}} + t_{\text{ramp}} \le t \le t_{\text{end}} - t_{\text{ramp}} \\
s \cdot \left[1 - \sigma\left(\frac{t - (t_{\text{end}} - t_{\text{ramp}})}{t_{\text{ramp}}}\right)\right], & t_{\text{end}} - t_{\text{ramp}} < t \le t_{\text{end}} \\
0, & t > t_{\text{end}}
\end{cases}$$

The retarded timeline parameter $\tau(t)$ is the cumulative integral:
$$\tau(t) = t_{\text{start}} + \int_{t_{\text{start}}}^t (1 - s_{\text{eff}}(t')) \, dt'$$
For discrete time steps:
$$\tau(t_{k+1}) = \tau(t_k) + (1 - s_{\text{eff}}(t_k)) \, \Delta t, \quad \tau(t_{\text{start}}) = t_{\text{start}}$$

The desired ground intercept is evaluated by interpolating along the nominal curve $\mathcal{C}_{\text{nom}}$:
$$\mathbf{p}_{\text{des}}(t) = \operatorname{Interp}_{\mathcal{C}_{\text{nom}}}(\tau(t))$$

- **When Mode is Ground Lock ($s = 1.0$)**:
  Outside the ramp, $1 - s_{\text{eff}} = 0 \implies \tau(t) \equiv t_{\text{start}} \implies \mathbf{p}_{\text{des}}(t) \equiv \mathbf{p}_{\text{nom}}(t_{\text{start}}) = \text{const}$.
- **When Mode is Slowdown ($s \in (0, 1)$)**:
  $\tau(t)$ advances at rate $(1 - s)$, moving the target point along the ground track at fraction $(1 - s)$ of nominal velocity.
- **When FMC is Inactive ($s_{\text{eff}} = 0$)**:
  $\tau(t) = t \implies \mathbf{p}_{\text{des}}(t) = \mathbf{p}_{\text{nom}}(t)$.

### 2.3 Step 3: Required Line-of-Sight Unit Vector
Given the instantaneous spacecraft position $\mathbf{s}(t)$ and desired ground intercept $\mathbf{p}_{\text{des}}(t)$ in ECEF:
$$\mathbf{d}(t) = \mathbf{p}_{\text{des}}(t) - \mathbf{s}(t)$$
$$\rho(t) = \|\mathbf{d}(t)\| \quad (\text{slant range})$$
$$\hat{\mathbf{u}}_{\text{los, ECEF}}(t) = \frac{\mathbf{d}(t)}{\rho(t)}$$

### 2.4 Step 4: FMC Correction Rotation Matrix
Express the desired line of sight in the programmed body frame $\mathcal{F}_{\text{prog}}$:
$$\hat{\mathbf{u}}_{\text{los, prog}}(t) = \mathbf{R}_{\text{prog}}(t) \, \mathbf{R}_{\text{ECEF} \to \text{VVLH}}(t) \, \hat{\mathbf{u}}_{\text{los, ECEF}}(t)$$

The current boresight in the sensor frame is $\hat{\mathbf{b}} = [0, 0, 1]^T$.
Assuming nominal mounting $\mathbf{R}_{\text{mount}} = \mathbf{I}$, the boresight in $\mathcal{F}_{\text{prog}}$ is $\hat{\mathbf{b}}_0 = [0, 0, 1]^T$.

We find the minimal rotation $\mathbf{R}_{\text{fmc}}(t)$ that rotates $\hat{\mathbf{b}}_0$ into $\hat{\mathbf{u}}_{\text{los, prog}}(t)$:
1. Dot product:
   $$c = \hat{\mathbf{b}}_0 \cdot \hat{\mathbf{u}}_{\text{los, prog}}(t) = u_{z, \text{prog}}(t)$$
2. Cross product:
   $$\mathbf{w} = \hat{\mathbf{b}}_0 \times \hat{\mathbf{u}}_{\text{los, prog}}(t) = \begin{bmatrix} -u_{y, \text{prog}} \\ u_{x, \text{prog}} \\ 0 \end{bmatrix}$$
3. Rotation Quaternion $\mathbf{q}_{\text{fmc}} = [q_x, q_y, q_z, q_w]^T$:
   - If $c > 0.999999999$ (vectors aligned): $\mathbf{q}_{\text{fmc}} = [0, 0, 0, 1]^T$.
   - If $c < -0.999999999$ (singularity / antipodal): 180° rotation about $+Y$.
   - General case:
     $$q_w = \sqrt{0.5 (1.0 + c)}$$
     $$\begin{bmatrix} q_x \\ q_y \\ q_z \end{bmatrix} = \frac{\mathbf{w}}{2 q_w}$$
     Normalize: $\mathbf{q}_{\text{fmc}} \leftarrow \frac{\mathbf{q}_{\text{fmc}}}{\|\mathbf{q}_{\text{fmc}}\|}$.

---

## 3. Attitude Composition Architecture

The total attitude rotation of the spacecraft body relative to VVLH is obtained by composing rotations:
$$\mathbf{R}_{\text{final}}(t) = \mathbf{R}_{\text{fmc}}(t) \, \mathbf{R}_{\text{prog}}(t)$$
In quaternion algebra (with `scipy.spatial.transform.Rotation` where multiplication represents successive extrinsic rotations):
$$\mathbf{q}_{\text{final}}(t) = \mathbf{q}_{\text{fmc}}(t) \otimes \mathbf{q}_{\text{prog}}(t)$$

### Physical Verification of Composition
- Suppose the programmed attitude is a pure Roll pendulum scan: $\phi(t) = 6^\circ \sin(\omega_{\text{scan}} t), \theta = 0, \psi = 0$.
- In nominal flight, the boresight swings laterally across track ($\pm 6^\circ$).
- When FMC is activated, $\mathbf{R}_{\text{fmc}}(t)$ adds the backward pitch angle ($\theta_{\text{fmc}} < 0$).
- Because $\hat{\mathbf{u}}_{\text{los, prog}}$ is calculated in the tilted frame $\mathcal{F}_{\text{prog}}$, the FMC pitch tilt is applied in the instantaneously rolled coordinates!
- The roll oscillation continues unaffected while the footprint ground velocity along the track is slowed down.

---

## 4. Kinematic Extraction via $SO(3)$ Lie Algebra

Finite differencing of Euler angles suffers from coordinate singularities, wrapping ambiguities at $\pm 180^\circ$, and kinematic frame mixing. In v4.0, angular velocity $\boldsymbol{\omega}$ and acceleration $\dot{\boldsymbol{\omega}}$ are extracted directly from the $SO(3)$ rotation sequence.

### 4.1 Body Angular Velocity Vector $(p, q, r)$
Between two consecutive time steps $t_k$ and $t_{k+1}$ ($\Delta t = t_{k+1} - t_k$):
1. Compute relative rotation in the body frame:
   $$\Delta \mathbf{R} = \mathbf{R}_{\text{final}}(t_k)^T \, \mathbf{R}_{\text{final}}(t_{k+1})$$
2. In quaternion representation:
   $$\Delta \mathbf{q} = \mathbf{q}_{\text{final}}^{-1}(t_k) \otimes \mathbf{q}_{\text{final}}(t_{k+1}) = [\Delta q_x, \Delta q_y, \Delta q_z, \Delta q_w]^T$$
   Ensure shortest path: if $\Delta q_w < 0$, invert $\Delta \mathbf{q} \leftarrow -\Delta \mathbf{q}$.
3. Rotation angle:
   $$\Delta \Phi = 2 \arccos(\operatorname{clip}(\Delta q_w, -1.0, 1.0))$$
4. Angular velocity vector in body frame:
   $$\text{If } \Delta \Phi < 10^{-10}\text{ rad} \implies \boldsymbol{\omega}_{\text{body}}(t_k) = [0, 0, 0]^T$$
   $$\text{Else } \boldsymbol{\omega}_{\text{body}}(t_k) = \frac{\Delta \Phi}{\Delta t \cdot \sin(\Delta \Phi / 2)} \begin{bmatrix} \Delta q_x \\ \Delta q_y \\ \Delta q_z \end{bmatrix}$$
   *(For small $\Delta t$, $\frac{\Delta \Phi}{\sin(\Delta \Phi / 2)} \approx 2$, yielding $\boldsymbol{\omega}_{\text{body}} \approx \frac{2}{\Delta t} [\Delta q_x, \Delta q_y, \Delta q_z]^T$.)*

### 4.2 Body Angular Acceleration Vector $(\dot{p}, \dot{q}, \dot{r})$
Using central differences for interior points:
$$\dot{\boldsymbol{\omega}}_{\text{body}}(t_k) = \frac{\boldsymbol{\omega}_{\text{body}}(t_{k+1}) - \boldsymbol{\omega}_{\text{body}}(t_{k-1})}{2 \Delta t}$$
With forward/backward differences at boundary points:
$$\dot{\boldsymbol{\omega}}_{\text{body}}(t_0) = \frac{\boldsymbol{\omega}_{\text{body}}(t_1) - \boldsymbol{\omega}_{\text{body}}(t_0)}{\Delta t}$$
$$\dot{\boldsymbol{\omega}}_{\text{body}}(t_K) = \frac{\boldsymbol{\omega}_{\text{body}}(t_K) - \boldsymbol{\omega}_{\text{body}}(t_{K-1})}{\Delta t}$$

---

## 5. Python Implementation Structure

```python
# src/attitude_designer/fmc/solver.py
import numpy as np
from dataclasses import dataclass
from typing import List, Optional, Tuple
from scipy.spatial.transform import Rotation

from attitude_designer.geometry.wgs84 import intersect_ray_wgs84
from attitude_designer.geometry.frames import construct_vvlh_frame

@dataclass
class FMCParameters:
    mode: str = "slowdown"          # "off", "slowdown", "ground_lock"
    slowdown_factor: float = 0.70    # s in [0.0, 1.0]
    t_start: float = 10.0            # FMC start time [s]
    t_end: float = 40.0              # FMC end time [s]
    t_ramp: float = 3.0              # Transition duration [s]
    max_pitch_deg: float = 30.0      # Maximum allowable FMC pitch [deg]

def compute_effective_slowdown(t: float, params: FMCParameters) -> float:
    """Compute smoothed slowdown factor s_eff(t) via quintic ramp."""
    if params.mode == "off":
        return 0.0
        
    s_target = 1.0 if params.mode == "ground_lock" else params.slowdown_factor
    
    if t < params.t_start or t > params.t_end:
        return 0.0
        
    t_ramp = max(params.t_ramp, 1e-4)
    
    # Entry ramp
    if t < params.t_start + t_ramp:
        u = (t - params.t_start) / t_ramp
        sigma = 10.0 * (u**3) - 15.0 * (u**4) + 6.0 * (u**5)
        return s_target * sigma
        
    # Exit ramp
    if t > params.t_end - t_ramp:
        u = (params.t_end - t) / t_ramp
        sigma = 10.0 * (u**3) - 15.0 * (u**4) + 6.0 * (u**5)
        return s_target * sigma
        
    return s_target

def solve_fmc_profile(
    time_array: np.ndarray,
    sat_ecef: np.ndarray,        # Shape (N, 3)
    sat_v_ecef: np.ndarray,      # Shape (N, 3)
    r_prog_vvlh: np.ndarray,     # Shape (N, 3, 3) rotation matrices
    params: FMCParameters,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Solve full FMC attitude composition across timeline.
    
    Returns
    -------
    r_final_vvlh : np.ndarray, shape (N, 3, 3)
        Total attitude matrices relative to VVLH.
    omega_body : np.ndarray, shape (N, 3)
        Body angular velocity (p, q, r) in rad/s.
    alpha_body : np.ndarray, shape (N, 3)
        Body angular acceleration (p_dot, q_dot, r_dot) in rad/s^2.
    """
    N = len(time_array)
    dt = time_array[1] - time_array[0] if N > 1 else 0.1
    
    # 1. Compute nominal ground intercepts
    p_nom = np.zeros((N, 3), dtype=np.float64)
    boresight_sensor = np.array([0.0, 0.0, 1.0])
    
    for k in range(N):
        vvlh = construct_vvlh_frame(sat_ecef[k], sat_v_ecef[k])
        # r_prog is VVLH -> Body, so Body -> VVLH is r_prog.T
        r_prog = r_prog_vvlh[k]
        u_body = boresight_sensor
        u_vvlh = r_prog.T @ u_body
        u_ecef = vvlh.r_vvlh_to_ecef @ u_vvlh
        
        hit = intersect_ray_wgs84(sat_ecef[k], u_ecef)
        if hit is not None:
            p_nom[k] = hit.intercept_ecef
        else:
            p_nom[k] = sat_ecef[k] - 560000.0 * (sat_ecef[k] / np.linalg.norm(sat_ecef[k]))

    # 2. Compute cumulative tau(t)
    tau = np.zeros(N, dtype=np.float64)
    tau[0] = time_array[0]
    for k in range(1, N):
        s_eff = compute_effective_slowdown(time_array[k-1], params)
        tau[k] = tau[k-1] + (1.0 - s_eff) * (time_array[k] - time_array[k-1])
        
    # 3. Interpolate desired ground points p_des(t)
    p_des = np.zeros((N, 3), dtype=np.float64)
    for axis in range(3):
        p_des[:, axis] = np.interp(tau, time_array, p_nom[:, axis])
        
    # 4. Compute FMC correction rotation R_fmc
    r_final_vvlh = np.zeros((N, 3, 3), dtype=np.float64)
    
    for k in range(N):
        if params.mode == "off" or (time_array[k] < params.t_start and time_array[k] > params.t_end):
            r_final_vvlh[k] = r_prog_vvlh[k]
            continue
            
        vvlh = construct_vvlh_frame(sat_ecef[k], sat_v_ecef[k])
        los_ecef = p_des[k] - sat_ecef[k]
        los_norm = np.linalg.norm(los_ecef)
        u_los_ecef = los_ecef / (los_norm if los_norm > 1e-6 else 1.0)
        
        # Desired LOS in programmed body frame
        u_los_vvlh = vvlh.r_ecef_to_vvlh @ u_los_ecef
        u_los_prog = r_prog_vvlh[k] @ u_los_vvlh
        
        b0 = boresight_sensor
        c = float(np.dot(b0, u_los_prog))
        
        if c > 0.99999999:
            r_fmc = np.eye(3)
        else:
            w = np.cross(b0, u_los_prog)
            qw = np.sqrt(0.5 * (1.0 + c))
            q_vec = w / (2.0 * qw)
            q = np.array([q_vec[0], q_vec[1], q_vec[2], qw])
            q /= np.linalg.norm(q)
            r_fmc = Rotation.from_quat(q).as_matrix()
            
        r_final_vvlh[k] = r_fmc @ r_prog_vvlh[k]
        
    # 5. Extract angular velocities via SO(3) log
    quats = Rotation.from_matrix(r_final_vvlh).as_quat()  # (N, 4)
    omega_body = np.zeros((N, 3), dtype=np.float64)
    
    for k in range(N - 1):
        q_k = quats[k]
        q_kp1 = quats[k + 1]
        
        # Relative quaternion: q_rel = q_k.inv * q_kp1
        r_k = Rotation.from_quat(q_k)
        r_kp1 = Rotation.from_quat(q_kp1)
        r_rel = r_k.inv() * r_kp1
        
        rotvec = r_rel.as_rotvec()
        omega_body[k] = rotvec / dt
        
    omega_body[-1] = omega_body[-2]
    
    # 6. Extract angular accelerations via central differences
    alpha_body = np.zeros((N, 3), dtype=np.float64)
    alpha_body[1:-1] = (omega_body[2:] - omega_body[:-2]) / (2.0 * dt)
    alpha_body[0] = (omega_body[1] - omega_body[0]) / dt
    alpha_body[-1] = (omega_body[-1] - omega_body[-2]) / dt
    
    return r_final_vvlh, omega_body, alpha_body
```

---

## 6. Verification Benchmarks

| Metric / Scenario | Setup | Analytical Target | Acceptance Criteria |
|:---|:---|:---|:---|
| **Identity when Off** | $s=0.0$ or `mode="off"` | $\mathbf{R}_{\text{final}}(t) \equiv \mathbf{R}_{\text{prog}}(t)$ | $\|\mathbf{R}_{\text{final}} - \mathbf{R}_{\text{prog}}\| < 10^{-14}$ |
| **Ground Lock Invariance** | $s=1.0$, $t \in [t_{\text{start}}+t_{\text{ramp}}, t_{\text{end}}-t_{\text{ramp}}]$ | Boresight intercept $\mathbf{p}_{\text{ground}}(t) = \mathbf{p}_0$ | Drift $< 10\text{ cm}$ over $30\text{ s}$ |
| **Pitch Rate Nadir Match** | $s=0.70$ on $561\text{ km}$ circular orbit | $q = \omega_y \approx -0.542^\circ/\text{s}$ | $\pm 0.01^\circ/\text{s}$ |
| **Lie Algebra Rate Norm** | Pure roll scan $\pm 6^\circ$ at $0.2\text{ Hz}$ | Matches analytical derivative $6^\circ \cdot 2\pi(0.2) \cos(\omega t)$ | Error $< 10^{-6}\text{ rad/s}$ |
| **Continuity Across Ramp** | Transition from hold to FMC | Zero acceleration jump at boundary | $|\Delta \dot{\boldsymbol{\omega}}| < 10^{-5}\text{ rad/s}^2$ |

