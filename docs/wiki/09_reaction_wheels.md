---
title: 09. Reaction Wheels & Actuator Allocation
category: ADCS Subsystems
tags: [reaction wheels, actuators, allocation, pseudo-inverse, pyramid, torque, momentum]
summary: Mathematical models for reaction wheel configurations, Moore-Penrose pseudo-inverse torque allocation, failure diagnostics, and controllability rank metrics.
---

# 09. Reaction Wheels & Actuator Allocation

Reaction wheels (RWs) are the primary attitude control actuators for agile pointing and scanning. STK Attitude Designer models arbitrary $N$-wheel configurations, maps 3-axis body torques to wheel torques, and tracks wheel speeds and angular momentum saturation.

---

## 1. Wheel Architectures & Geometries

Let $N \ge 3$ be the number of reaction wheels. Each wheel $i \in \{1, \dots, N\}$ is defined by its unit spin axis vector $\mathbf{a}_i = [a_{x,i}, a_{y,i}, a_{z,i}]^T$ in the spacecraft body frame.

The **Wheel Configuration Matrix** $\mathbf{W} \in \mathbb{R}^{3 \times N}$ is formed by concatenating the column vectors:
$$\mathbf{W} = \begin{bmatrix} \mathbf{a}_1 & \mathbf{a}_2 & \cdots & \mathbf{a}_N \end{bmatrix} = \begin{bmatrix} a_{x,1} & a_{x,2} & \cdots & a_{x,N} \\ a_{y,1} & a_{y,2} & \cdots & a_{y,N} \\ a_{z,1} & a_{z,2} & \cdots & a_{z,N} \end{bmatrix}$$

```mermaid
graph TD
    subgraph Configs ["Predefined Wheel Architectures"]
        P4["4-Wheel Pyramid (Cant Angle beta = 54.74 deg)"]
        O3["3-Axis Orthogonal (X, Y, Z aligned)"]
        CUSTOM["N-Wheel Custom Configuration"]
    end

    subgraph Matrix ["Torque Allocation Engine"]
        W["Wheel Matrix W (3 x N)"]
        PINV["Moore-Penrose Pseudo-Inverse: W^+ = W^T (W W^T)^-1"]
        NULL["Nullspace Vector: N(W) for Momentum Dumping"]
    end

    Configs --> W
    W --> PINV
    PINV --> TORQUE["tau_wheel = - W^+ * tau_body"]
```

### 1.1 The Classic 4-Wheel Pyramid
The application measures cant $\theta$ **from body +Z**, with default
$\theta=\arccos(1/\sqrt{3})=54.735610317^\circ$. The equivalent elevation in the
formulas below is $\beta=90^\circ-\theta=35.264389683^\circ$.
Azimuths are 45, 135, 225 and 315 degrees. Each normalized axis is
`[sin(theta)*cos(azimuth), sin(theta)*sin(azimuth), cos(theta)]`.
$$\mathbf{a}_1 = \begin{bmatrix} \cos\beta \cos 45^\circ \\ \cos\beta \sin 45^\circ \\ \sin\beta \end{bmatrix}, \quad \mathbf{a}_2 = \begin{bmatrix} -\cos\beta \cos 45^\circ \\ \cos\beta \sin 45^\circ \\ \sin\beta \end{bmatrix}$$
$$\mathbf{a}_3 = \begin{bmatrix} -\cos\beta \cos 45^\circ \\ -\cos\beta \sin 45^\circ \\ \sin\beta \end{bmatrix}, \quad \mathbf{a}_4 = \begin{bmatrix} \cos\beta \cos 45^\circ \\ -\cos\beta \sin 45^\circ \\ \sin\beta \end{bmatrix}$$

---

## 2. Torque Allocation: Moore-Penrose Pseudo-Inverse

By Newton's third law, the control torque exerted on the spacecraft body is the negative of the sum of internal wheel torques:
$$\boldsymbol{\tau}_{\text{body}} = -\mathbf{W} \boldsymbol{\tau}_{\text{wheel}}$$

For $N > 3$ wheels, the system is underdetermined. The minimum-norm torque allocation is obtained using the **Moore-Penrose pseudo-inverse** $\mathbf{W}^+ \in \mathbb{R}^{N \times 3}$:
$$\mathbf{W}^+ = \mathbf{W}^T \left( \mathbf{W} \mathbf{W}^T \right)^{-1}$$
$$\boldsymbol{\tau}_{\text{wheel}} = -\mathbf{W}^+ \boldsymbol{\tau}_{\text{body}}$$

### Properties of the Pseudo-Inverse
* Minimizes total instantaneous motor power dissipation: $P_{\text{loss}} \propto \sum_{i=1}^N \tau_{w, i}^2 = \|\boldsymbol{\tau}_{\text{wheel}}\|_2^2$.
* When all wheels are operational in the isotropic pyramid, $\mathbf{W} \mathbf{W}^T = \frac{4}{3} \mathbf{I}_{3 \times 3}$.

---

## 3. Wheel Dynamics: Integration of Speed & Momentum

Let $J_w$ be the axial rotor moment of inertia of each wheel ($\text{kg}\cdot\text{m}^2$). The wheel spin speed $\Omega_i(t)$ [$\text{rad/s}$] and angular momentum $h_{w,i}(t)$ [$\text{N}\cdot\text{m}\cdot\text{s}$] evolve according to:
$$h_{w,i}(t) = h_{w,i}(0) + \int_0^t \tau_{w,i}(\tau) \, d\tau$$
$$\Omega_i(t) = \frac{h_{w,i}(t)}{J_w}$$
$$\Omega_{i, \text{rpm}}(t) = \Omega_i(t) \cdot \frac{60}{2\pi}$$

### Total Stored Momentum Vector
The total angular momentum stored in the reaction wheel cluster projected into the spacecraft body frame is:
$$\mathbf{H}_{\text{rw}}(t) = \mathbf{W} \mathbf{h}_w(t) = \sum_{i=1}^N \mathbf{a}_i h_{w,i}(t)$$

---

## 4. Controllability & Actuator Health Diagnostics

The **WheelPanel** provides real-time health and controllability metrics:
1. **Rank Check**: Computes $\operatorname{rank}(\mathbf{W})$. 
   * If $\operatorname{rank}(\mathbf{W}) = 3$: Spacecraft is fully controllable in 3 dimensions.
   * If $\operatorname{rank}(\mathbf{W}) < 3$: Spacecraft is **underactuated** (loss of 3-axis control).
2. **Condition Number $\kappa(\mathbf{W})$**: Ratio of largest to smallest singular value:
   $$\kappa(\mathbf{W}) = \frac{\sigma_{\max}(\mathbf{W})}{\sigma_{\min}(\mathbf{W})}$$
   * $\kappa \approx 1.0 - 2.0$: Excellent, well-conditioned authority.
   * $\kappa > 10.0$: Ill-conditioned; requires excessive wheel torque along the weak axis.
3. **Failure Simulation**: Unchecking any wheel's `Enabled` box removes its column from $\mathbf{W}$. The solver instantly recomputes $\mathbf{W}^+$, updates condition numbers, and verifies whether the remaining wheels can sustain the mission profile.

## 5. v4 presets and body torque authority

A wheel's maximum torque is a scalar limit about its own spin axis. It is not
an independent X/Y/Z spacecraft torque capability. With `A = W`, the complete
assembly obeys `tau_body = -A @ tau_wheels`.

| Preset | Normalized body-frame axes |
| --- | --- |
| 3-Wheel Orthogonal | `[1,0,0]`, `[0,1,0]`, `[0,0,1]` |
| 4-Wheel Pyramid | Formula above, adjustable cant from +Z |
| 4-Wheel Symmetric / Tetrahedral | `[1,1,1]`, `[1,-1,-1]`, `[-1,1,-1]`, `[-1,-1,1]`, all divided by `sqrt(3)` |
| Custom | Arbitrary N >= 3 nonzero finite vectors, normalized before allocation |

`wheel_configuration_metrics(wheels)` exposes active A, original active indices,
active count, rank, condition number, controllability, physical pure-axis torque
authority and the authority of the configured allocator. Arrays of authority have
X/Y/Z rows and positive/negative magnitude columns. Rank below three gives loss of
three-axis control and infinite three-axis condition number.

Pure-axis authority maximizes `lambda` subject to `-A @ tau = lambda * e_axis`
and each wheel's derated bipolar torque limit, so transverse torque must be zero.
Three bounded linear programs provide the six symmetric directional magnitudes.
The [SciPy linear-programming interface](https://docs.scipy.org/doc/scipy/reference/optimize.linprog-highs.html)
supplies the existing-dependency solver. The old `axis_torque_envelope_Nm` is retained
as a projection/support diagnostic; it can include transverse torque and must not
be used as pure-axis authority. These directional maxima cannot all be commanded
simultaneously as independent body-axis bounds.

For identical rotor limits T, orthogonal pure-axis authority is T. Both isotropic
four-wheel presets give `4*T/sqrt(3)` along each signed body axis and satisfy
`A @ A.T = (4/3)*I`. Production allocation continues to minimize weighted wheel
torque norm. With unequal limits or weights it may reach a rotor limit before the
physical envelope; `allocator_body_torque_authority_Nm` makes that distinction explicit.

Use `AdcsConfig.set_wheel_geometry(...)` for presets and custom axes. Once Pyramid
is selected, `set_pyramid_cant_angle(...)` or assignment to `pyramid_cant_angle_deg`
rebuilds axes while preserving limits, weights, initial RPM and disabled states.
Project schema v4 persists `wheel_geometry`, every normalized body-axis vector,
wheel limits, allocation weight, enabled state, initial RPM and
`pyramid_cant_angle_deg`. That angle is always measured **from body +Z**; it is
never serialized as the complementary elevation from the XY plane. Custom files
retain their stored axes without preset regeneration, while Pyramid reloads the
stored cant and preserves all per-wheel engineering fields. Legacy files retain
their stored axes as Custom. The wheel panel supplies the
same presets, cant editor, authority display, arbitrary wheel editing and failure
checkboxes; edits invalidate results and trigger the existing ADCS calculation.

## 6. Mission/FMC feasibility API

`analyze_project_fmc(project, fmc_result)` uses current hardware and body limits.
It passes Phase 4's physical body kinematics through `analyze_adcs`, preserving
the rigid-body, allocation, trapezoidal momentum and signed RPM implementations.
The selected preliminary model is `I*alpha + omega cross (I*omega)` plus the
existing additive disturbance load. Wheel gyroscopic feedback is not included.

The result keeps separate Geometry, ADCS and combined FMC statuses. Saturation
always fails mission feasibility regardless of the legacy non-strict display
policy. Wheel timelines remain in the referenced `AdcsSolution`; summaries expose
usage, margins, signed RPM extrema and the limiting quantity, wheel and time.

`maximum_feasible_slowdown(...)` evaluates the real Phase 4 law and ADCS engine.
Default target margin is 15%, resolution 0.01 and budget 128 evaluations. It checks
nominal feasibility and full Slowdown first, then searches a descending grid;
features narrower than the resolution can be missed. Optional bisection requires
`assume_monotonic=True`, five monotonicity probes and consistent subsequent brackets;
otherwise it falls back to the grid. Iterations are bounded (default 24).
Ground Lock is reported independently because its acquisition differs from
Slowdown(s=1). Requested FMC is preserved. A failed nominal baseline returns no
recommendation; an exhausted budget is explicitly unresolved.

The Phase 6 unified mission pipeline consumes these APIs without regenerating the
wheel configuration. Full mission UI presentation remains Phase 7 work; neither
the feasibility API nor the pipeline requires the GUI.
