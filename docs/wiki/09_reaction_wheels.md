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
The standard NASA/ESA redundant arrangement consists of 4 wheels arranged on the faces of a regular pyramid with cant angle $\beta$ from the horizontal plane:
* Optimal isotropic cant angle: $\beta = \arctan(1/\sqrt{2}) \approx 54.74^\circ$, producing equal torque capability across all three axes.
$$\mathbf{a}_1 = \begin{bmatrix} \cos\beta \cos 45^\circ \\ \cos\beta \sin 45^\circ \\ \sin\beta \end{bmatrix}, \quad \mathbf{a}_2 = \begin{bmatrix} -\cos\beta \cos 45^\circ \\ \cos\beta \sin 45^\circ \\ \sin\beta \end{bmatrix}$$
$$\mathbf{a}_3 = \begin{bmatrix} -\cos\beta \cos 45^\circ \\ -\cos\beta \sin 45^\circ \\ \sin\beta \end{bmatrix}, \quad \mathbf{a}_4 = \begin{bmatrix} \cos\beta \cos 45^\circ \\ -\cos\beta \sin 45^\circ \\ \sin\beta \end{bmatrix}$$

---

## 2. Torque Allocation: Moore-Penrose Pseudo-Inverse

By Newton's third law, the control torque exerted on the spacecraft body is the negative of the sum of internal wheel torques:
$$\boldsymbol{\tau}_{\text{body}} = -\mathbf{W} \boldsymbol{\tau}_{\text{wheel}}$$

For $N > 3$ wheels, the system is over-determined (under-constrained). The minimum-norm least-squares torque allocation is obtained using the **Moore-Penrose pseudo-inverse** $\mathbf{W}^+ \in \mathbb{R}^{N \times 3}$:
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

