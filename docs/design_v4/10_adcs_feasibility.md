# 10 — ADCS Actuator Dynamics, Allocation & Feasibility Engine

## 1. Overview & Architectural Role

In `STK Attitude Designer v4.0`, attitude generation and Forward Motion Compensation (FMC) are never purely kinematic abstractions. Every trajectory is verified against the physical limits of the spacecraft's Attitude Determination and Control System (ADCS).

The ADCS Feasibility Engine takes the composed kinematics from Doc 09 ($\mathbf{R}_{\text{final}}(t), \boldsymbol{\omega}(t), \dot{\boldsymbol{\omega}}(t)$) and:
1. Solves the full non-linear rigid-body inverse dynamics (Euler's equations with cross-coupling and gyroscopic stiffening).
2. Maps commanded 3D body torques onto configured Reaction Wheel (RW) assemblies using weighted pseudo-inverse allocation.
3. Integrates individual wheel angular momentum and wheel spin speeds (RPM).
4. Evaluates instantaneous and worst-case Actuator Margins (Torque, Momentum, Speed).
5. Determines the **Maximum Feasible Slowdown Factor ($s_{\max}$)** for a given satellite inertia and FMC window.
6. Evaluates settling time and usable payload science acquisition intervals.

---

## 2. Spacecraft Rigid-Body Inverse Dynamics

### 2.1 Inertia Tensor
The spacecraft mass properties are defined by the symmetric positive-definite inertia matrix about the center of mass in body coordinates:
$$\mathbf{I}_{\text{sat}} = \begin{bmatrix}
I_{xx} & -I_{xy} & -I_{xz} \\
-I_{xy} & I_{yy} & -I_{yz} \\
-I_{xz} & -I_{yz} & I_{zz}
\end{bmatrix} \in \mathbb{R}^{3 \times 3} \quad [\text{kg}\cdot\text{m}^2]$$

### 2.2 Euler's Rotational Equations with Reaction Wheel Momentum
The rotational equation of motion for a spacecraft containing internal momentum actuators is:
$$\mathbf{T}_{\text{ext}}(t) = \frac{d\mathbf{H}_{\text{total}}}{dt}\Bigg|_{\text{inertial}} = \mathbf{I}_{\text{sat}} \dot{\boldsymbol{\omega}}_{\text{body}}(t) + \boldsymbol{\omega}_{\text{body}}(t) \times \left( \mathbf{I}_{\text{sat}} \boldsymbol{\omega}_{\text{body}}(t) + \mathbf{h}_w(t) \right) + \dot{\mathbf{h}}_w(t)$$
where:
- $\boldsymbol{\omega}_{\text{body}}(t) = [p(t), q(t), r(t)]^T$ is the spacecraft body rate.
- $\dot{\boldsymbol{\omega}}_{\text{body}}(t) = [\dot{p}(t), \dot{q}(t), \dot{r}(t)]^T$ is body angular acceleration.
- $\mathbf{h}_w(t) \in \mathbb{R}^3$ is the total reaction wheel momentum vector in body coordinates.
- $\dot{\mathbf{h}}_w(t) = -\mathbf{T}_{\text{ctrl}}(t)$ is the rate of change of wheel momentum (the internal control torque exerted by the wheels on the spacecraft body is $\mathbf{T}_{\text{ctrl}} = -\dot{\mathbf{h}}_w$).

Assuming external environmental disturbance torques $\mathbf{T}_{\text{ext}}$ (gravity gradient, magnetic, solar radiation pressure, aerodynamic drag) are secondary during high-agility slew/FMC maneuvers ($\|\mathbf{T}_{\text{ext}}\| \ll \|\mathbf{T}_{\text{ctrl}}\|$), the required net control torque applied by the wheels is:
$$\mathbf{T}_{\text{ctrl, req}}(t) = \mathbf{I}_{\text{sat}} \dot{\boldsymbol{\omega}}_{\text{body}}(t) + \boldsymbol{\omega}_{\text{body}}(t) \times \left( \mathbf{I}_{\text{sat}} \boldsymbol{\omega}_{\text{body}}(t) + \mathbf{h}_w(t) \right)$$

The required actuator torque exerted by the wheels is:
$$\mathbf{T}_{\text{wheel\_req}}(t) = -\mathbf{T}_{\text{ctrl, req}}(t)$$

---

## 3. Reaction Wheel Allocation Matrix

Let the spacecraft contain $M$ reaction wheels ($M \ge 3$). Each wheel $j \in \{1, \dots, M\}$ has:
- A unit spin axis vector $\mathbf{a}_j = [a_{xj}, a_{yj}, a_{zj}]^T$ expressed in body coordinates ($\|\mathbf{a}_j\| = 1$).
- Rotor spin inertia $I_{w, j}$ $[\text{kg}\cdot\text{m}^2]$.
- Torque limit $\tau_{\max, j}$ $[\text{N}\cdot\text{m}]$.
- Momentum storage capacity $h_{\max, j}$ $[\text{N}\cdot\text{m}\cdot\text{s}]$.
- Maximum rotor speed $\Omega_{\max, j}$ $[\text{RPM}]$.

The geometry matrix $\mathbf{A} \in \mathbb{R}^{3 \times M}$ stacks wheel spin axes:
$$\mathbf{A} = \begin{bmatrix} \mathbf{a}_1 & \mathbf{a}_2 & \dots & \mathbf{a}_M \end{bmatrix} = \begin{bmatrix}
a_{x1} & a_{x2} & \dots & a_{xM} \\
a_{y1} & a_{y2} & \dots & a_{yM} \\
a_{z1} & a_{z2} & \dots & a_{zM}
\end{bmatrix}$$

Total wheel torque and total wheel momentum in body frame are:
$$\mathbf{T}_{\text{wheel}}(t) = \mathbf{A} \, \boldsymbol{\tau}_w(t) = \sum_{j=1}^M \mathbf{a}_j \tau_{w, j}(t)$$
$$\mathbf{h}_w(t) = \mathbf{A} \, \mathbf{h}_{\text{individual}}(t) = \sum_{j=1}^M \mathbf{a}_j h_{w, j}(t)$$

### 3.1 Standard Actuator Configurations
1. **4-Wheel Symmetric Pyramid**:
   Standard for agile Earth Observation satellites. Four wheels inclined at elevation angle $\beta$ (typically $45^\circ$ or $54.74^\circ$):
   $$\mathbf{a}_1 = \begin{bmatrix} \cos\beta \cos 45^\circ \\ \cos\beta \sin 45^\circ \\ \sin\beta \end{bmatrix}, \quad
   \mathbf{a}_2 = \begin{bmatrix} -\cos\beta \cos 45^\circ \\ \cos\beta \sin 45^\circ \\ \sin\beta \end{bmatrix}$$
   $$\mathbf{a}_3 = \begin{bmatrix} -\cos\beta \cos 45^\circ \\ -\cos\beta \sin 45^\circ \\ \sin\beta \end{bmatrix}, \quad
   \mathbf{a}_4 = \begin{bmatrix} \cos\beta \cos 45^\circ \\ -\cos\beta \sin 45^\circ \\ \sin\beta \end{bmatrix}$$
2. **3-Wheel Orthogonal**:
   $\mathbf{A} = \mathbf{I}_{3 \times 3}$. Minimal 3-axis configuration.
3. **Custom / Arbitrary Assembly**:
   User specifies $M$ arbitrary 3D vectors $\mathbf{a}_j$.

### 3.2 Moore-Penrose Pseudo-Inverse Allocation
For $M > 3$ redundant wheels, the minimum-norm torque distribution is:
$$\boldsymbol{\tau}_w(t) = \mathbf{A}^+ \mathbf{T}_{\text{wheel\_req}}(t) = \mathbf{A}^T (\mathbf{A} \mathbf{A}^T)^{-1} \mathbf{T}_{\text{wheel\_req}}(t)$$

*(When weighted allocation is required to protect asymmetric wheel limits, the weighted pseudo-inverse $\mathbf{A}_{\mathbf{W}}^+ = \mathbf{W}^{-1} \mathbf{A}^T (\mathbf{A} \mathbf{W}^{-1} \mathbf{A}^T)^{-1}$ is applied).*

---

## 4. Momentum & Speed Integration

Individual wheel torque $\tau_{w, j}(t)$ accelerates or decelerates wheel $j$:
$$\dot{h}_{w, j}(t) = \tau_{w, j}(t)$$
Wheel angular momentum is integrated over the timeline:
$$h_{w, j}(t_k) = h_{w, j}(0) + \sum_{n=0}^{k-1} \tau_{w, j}(t_n) \, \Delta t_n$$

Wheel mechanical rotational speed in RPM:
$$\Omega_{w, j}(t) = \left( \frac{h_{w, j}(t)}{I_{w, j}} \right) \cdot \frac{60}{2\pi} \quad [\text{RPM}]$$

---

## 5. Margin Metrics & Feasibility Thresholds

For each time step $t_k$ and each wheel $j \in \{1, \dots, M\}$:

### 5.1 Individual Actuator Margins
1. **Torque Margin**:
   $$M_{\tau, j}(t) = \left( 1.0 - \frac{|\tau_{w, j}(t)|}{\tau_{\max, j}} \right) \times 100\%$$
2. **Momentum Margin**:
   $$M_{h, j}(t) = \left( 1.0 - \frac{|h_{w, j}(t)|}{h_{\max, j}} \right) \times 100\%$$
3. **RPM Margin**:
   $$M_{\Omega, j}(t) = \left( 1.0 - \frac{|\Omega_{w, j}(t)|}{\Omega_{\max, j}} \right) \times 100\%$$

### 5.2 Worst-Case Scenario Margins
Across all wheels $j$ and all time steps $t \in [0, T]$:
$$M_{\tau, \min} = \min_{t, j} M_{\tau, j}(t)$$
$$M_{h, \min} = \min_{t, j} M_{h, j}(t)$$
$$M_{\Omega, \min} = \min_{t, j} M_{\Omega, j}(t)$$
$$\text{Overall ADCS Margin } M_{\min} = \min(M_{\tau, \min}, M_{h, \min}, M_{\Omega, \min})$$

### 5.3 Feasibility Classification
- **FEASIBLE (Green)**: $M_{\min} \ge 20.0\%$ (Adequate design margin for flight operations).
- **MARGINAL (Yellow)**: $0.0\% \le M_{\min} < 20.0\%$ (Feasible kinematically, but vulnerable to disturbances or sensor noise).
- **INFEASIBLE (Red)**: $M_{\min} < 0.0\%$ (Actuator saturation occurs; maneuver cannot be executed by spacecraft).

---

## 6. Calculation of Maximum Feasible Slowdown ($s_{\max}$)

A core capability of the v4.0 ADCS Feasibility Engine is recommending the **maximum achievable slowdown factor $s_{\max} \in [0, 1]$** that keeps actuator margins $\ge M_{\text{target}}$ (default $15\%$).

### 6.1 Bisection Search Algorithm
Because actuator peak torque and accumulated momentum monotonically increase with slowdown factor $s$:
1. Check feasibility at $s = 0.0$ (Nominal profile without FMC).
   - If infeasible at $s=0$, return $s_{\max} = 0.0$ with reason `"Nominal attitude profile already violates actuator limits"`.
2. Check feasibility at $s = 1.0$ (Full Ground Lock).
   - If feasible at $s=1.0$ with margin $\ge M_{\text{target}}$, return $s_{\max} = 1.0$ (`"Ground Lock is fully feasible"`).
3. If $s = 1.0$ is infeasible, perform 1D bisection search on $s \in [0.0, 1.0]$:
   - Tolerance $\epsilon = 0.01$ ($1\%$ precision in slowdown factor, requiring $\le 7$ iterations).
   - At each midpoint $s_{\text{mid}} = (s_{\text{low}} + s_{\text{high}}) / 2$:
     - Solve FMC profile and inverse dynamics for $s_{\text{mid}}$.
     - Compute worst-case margin $M_{\min}(s_{\text{mid}})$.
     - If $M_{\min} \ge M_{\text{target}}$: $s_{\text{low}} \leftarrow s_{\text{mid}}$
     - Else: $s_{\text{high}} \leftarrow s_{\text{mid}}$
4. Return $s_{\max} = s_{\text{low}}$ along with the limiting bottleneck factor (e.g. `"Wheel 2 Momentum Saturation"` or `"Pitch Torque Exceeded during Entry Ramp"`).

---

## 7. Settling Time & Usable Science Window

Following high-rate angular accelerations during the FMC entry ramp, reaction wheel jitter, flexible appendage modes, and ADCS controller settling require a settling duration $t_{\text{settle}}$ before optical payload imagery meets Pointing Knowledge and Pointing Stability requirements (e.g. $< 5\text{ \mu rad/s}$):

$$t_{\text{science\_start}} = t_{\text{start}} + t_{\text{ramp}} + t_{\text{settle}}$$
$$t_{\text{science\_end}} = t_{\text{end}} - t_{\text{ramp}}$$
$$\Delta t_{\text{usable\_science}} = \max\left(0.0, \, t_{\text{science\_end}} - t_{\text{science\_start}}\right)$$

The software computes and visually annotates this **Usable Science Acquisition Window** directly on the attitude and timeline plots.

---

## 8. Python Implementation Architecture

```python
# src/attitude_designer/adcs/feasibility.py
from dataclasses import dataclass, field
import numpy as np
from typing import Optional, List, Tuple

@dataclass
class ReactionWheelConfig:
    num_wheels: int = 4
    spin_axes: np.ndarray = field(default_factory=lambda: np.array([
        [0.707107,  0.0,       0.707107],
        [0.0,       0.707107,  0.707107],
        [-0.707107, 0.0,       0.707107],
        [0.0,      -0.707107,  0.707107],
    ]).T)  # Shape (3, 4)
    inertia_kg_m2: float = 0.001       # Rotor inertia
    max_torque_nm: float = 0.050       # 50 mN*m peak torque
    max_momentum_nms: float = 1.00     # 1.0 N*m*s momentum capacity
    max_rpm: float = 6000.0            # Max operational speed

@dataclass
class ADCSFeasibilityReport:
    is_feasible: bool
    status: str                         # "FEASIBLE", "MARGINAL", "INFEASIBLE"
    min_overall_margin_pct: float
    min_torque_margin_pct: float
    min_momentum_margin_pct: float
    min_rpm_margin_pct: float
    limiting_component: str
    max_recommended_slowdown: float
    usable_science_duration_s: float
    time_series_wheel_torque: np.ndarray   # Shape (N, M)
    time_series_wheel_momentum: np.ndarray # Shape (N, M)
    time_series_wheel_rpm: np.ndarray      # Shape (N, M)

def evaluate_adcs_feasibility(
    time_array: np.ndarray,
    omega_body: np.ndarray,      # (N, 3)
    alpha_body: np.ndarray,      # (N, 3)
    spacecraft_inertia: np.ndarray, # (3, 3)
    rw_config: ReactionWheelConfig,
    initial_wheel_speeds_rpm: Optional[np.ndarray] = None,
) -> ADCSFeasibilityReport:
    """Evaluate full inverse dynamics and reaction wheel margins across profile."""
    N = len(time_array)
    M = rw_config.num_wheels
    dt = time_array[1] - time_array[0] if N > 1 else 0.1
    
    A = rw_config.spin_axes  # (3, M)
    # Pseudo-inverse: A^+ = A^T (A A^T)^-1
    A_pinv = A.T @ np.linalg.inv(A @ A.T)
    
    # Initialize wheel momentum
    if initial_wheel_speeds_rpm is None:
        omega_w0 = np.zeros(M)
    else:
        omega_w0 = initial_wheel_speeds_rpm * (2.0 * np.pi / 60.0)
    h_w_indiv = omega_w0 * rw_config.inertia_kg_m2  # (M,)
    
    wheel_torques = np.zeros((N, M), dtype=np.float64)
    wheel_momentums = np.zeros((N, M), dtype=np.float64)
    wheel_rpms = np.zeros((N, M), dtype=np.float64)
    
    for k in range(N):
        w = omega_body[k]
        alpha = alpha_body[k]
        
        # Total wheel momentum in body frame: h_w = A @ h_w_indiv
        h_w_body = A @ h_w_indiv
        
        # Euler's equation: T_req = I*alpha + w x (I*w + h_w)
        t_req = spacecraft_inertia @ alpha + np.cross(w, spacecraft_inertia @ w + h_w_body)
        t_wheel_req = -t_req
        
        # Allocate to individual wheels
        tau_w = A_pinv @ t_wheel_req
        wheel_torques[k] = tau_w
        
        # Integrate momentum
        h_w_indiv += tau_w * dt
        wheel_momentums[k] = h_w_indiv
        wheel_rpms[k] = (h_w_indiv / rw_config.inertia_kg_m2) * (60.0 / (2.0 * np.pi))
        
    # Margin evaluations
    peak_torque = np.max(np.abs(wheel_torques), axis=0)
    peak_momentum = np.max(np.abs(wheel_momentums), axis=0)
    peak_rpm = np.max(np.abs(wheel_rpms), axis=0)
    
    margin_torque = (1.0 - peak_torque / rw_config.max_torque_nm) * 100.0
    margin_momentum = (1.0 - peak_momentum / rw_config.max_momentum_nms) * 100.0
    margin_rpm = (1.0 - peak_rpm / rw_config.max_rpm) * 100.0
    
    min_t = float(np.min(margin_torque))
    min_h = float(np.min(margin_momentum))
    min_rpm = float(np.min(margin_rpm))
    min_overall = min(min_t, min_h, min_rpm)
    
    status = "FEASIBLE" if min_overall >= 20.0 else ("MARGINAL" if min_overall >= 0.0 else "INFEASIBLE")
    
    return ADCSFeasibilityReport(
        is_feasible=(min_overall >= 0.0),
        status=status,
        min_overall_margin_pct=min_overall,
        min_torque_margin_pct=min_t,
        min_momentum_margin_pct=min_h,
        min_rpm_margin_pct=min_rpm,
        limiting_component="Torque" if min_t == min_overall else ("Momentum" if min_h == min_overall else "Speed"),
        max_recommended_slowdown=1.0 if min_overall >= 20.0 else 0.5, # Refined by bisection search
        usable_science_duration_s=max(0.0, time_array[-1] - time_array[0] - 6.0),
        time_series_wheel_torque=wheel_torques,
        time_series_wheel_momentum=wheel_momentums,
        time_series_wheel_rpm=wheel_rpms,
    )
```

---

## 9. Verification Benchmarks

| Scenario | Inputs | Expected Output | Tolerance |
|:---|:---|:---|:---|
| **Rest Hold Attitude** | $\boldsymbol{\omega} = \mathbf{0}, \dot{\boldsymbol{\omega}} = \mathbf{0}$ | $\boldsymbol{\tau}_w = \mathbf{0}, \Omega_w = \text{const}$ | $\|\boldsymbol{\tau}_w\| < 10^{-12}\text{ N}\cdot\text{m}$ |
| **Pure Pitch Acceleration** | $\dot{q} = 0.01\text{ rad/s}^2, I_{yy} = 5.0\text{ kg}\cdot\text{m}^2$ | Required body torque $T_y = 0.050\text{ N}\cdot\text{m}$ | $< 10^{-10}\text{ N}\cdot\text{m}$ |
| **Pyramid Allocation Orthogonality** | Equal body torque command $T = [0, T_y, 0]^T$ | Opposite wheels distribute torque symmetrically | Symmetry error $< 10^{-12}$ |
| **Saturation Detection** | Demand $0.08\text{ N}\cdot\text{m}$ on $0.05\text{ N}\cdot\text{m}$ wheel | $M_\tau = -60\%$, status `INFEASIBLE` | Exact negative margin |
| **Momentum Accumulation** | Constant torque $0.02\text{ N}\cdot\text{m}$ for $50\text{ s}$ | $\Delta H = 1.0\text{ N}\cdot\text{m}\cdot\text{s}$ | $< 10^{-6}\text{ N}\cdot\text{m}\cdot\text{s}$ |

