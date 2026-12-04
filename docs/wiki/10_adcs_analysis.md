---
title: 10. Preliminary ADCS Analysis Pipeline
category: ADCS Subsystems
tags: [adcs, euler equations, torque, dynamics, disturbance, gravity gradient, magnetic]
summary: Physics and deterministic differential equations governing rigid-body spacecraft dynamics, disturbance torques, and actuator load calculations.
---

# 10. Preliminary ADCS Analysis Pipeline

When **Preliminary ADCS** fidelity is enabled, STK Attitude Designer evaluates the full rotational equations of motion for the coupled spacecraft bus and reaction wheel cluster.

---

## 1. Euler Rotational Equations with Reaction Wheels

The rotational dynamics of a rigid spacecraft containing an internal momentum exchange system (reaction wheels) are governed by Euler's equations:
$$\mathbf{I}_{\text{sc}} \dot{\boldsymbol{\omega}} + \boldsymbol{\omega} \times \left( \mathbf{I}_{\text{sc}} \boldsymbol{\omega} + \mathbf{H}_{\text{rw}} \right) = \boldsymbol{\tau}_{\text{ext}} - \dot{\mathbf{H}}_{\text{rw}}$$

Where:
* $\mathbf{I}_{\text{sc}}$: Spacecraft inertia tensor ($3 \times 3$, $\text{kg}\cdot\text{m}^2$).
* $\boldsymbol{\omega} = [p, q, r]^T$: Spacecraft angular rate vector in the body frame ($\text{rad/s}$).
* $\dot{\boldsymbol{\omega}} = [\dot{p}, \dot{q}, \dot{r}]^T$: Angular acceleration vector in the body frame ($\text{rad/s}^2$).
* $\mathbf{H}_{\text{rw}} = \sum_{i=1}^N \mathbf{a}_i h_{w,i}$: Total angular momentum stored in reaction wheels ($\text{N}\cdot\text{m}\cdot\text{s}$).
* $\dot{\mathbf{H}}_{\text{rw}} = \sum_{i=1}^N \mathbf{a}_i \tau_{w,i}$: Time rate of change of wheel angular momentum ($\text{N}\cdot\text{m}$).
* $\boldsymbol{\tau}_{\text{ext}}$: Net external environmental disturbance torques ($\text{N}\cdot\text{m}$).

```mermaid
flowchart LR
    K[Kinematic Profile: omega, alpha] --> ID[Euler Inverse Dynamics]
    DIST[Disturbance Models: Gravity & Mag] --> ID
    ID --> TBODY["Required Control Torque: tau_body"]
    TBODY --> RW["Actuator Allocation: tau_wheel = -W^+ * tau_body"]
    RW --> SAT{"Check Limits: tau_w <= tau_max, h_w <= h_max"}
    SAT -->|Pass| OK[Feasible Profile]
    SAT -->|Fail| WARN[Flag Saturation Violation]
```

To follow the commanded kinematic trajectory $(\boldsymbol{\omega}, \dot{\boldsymbol{\omega}})$, the required internal control torque exerted on the body is:
$$\boldsymbol{\tau}_{\text{control}} = \mathbf{I}_{\text{sc}} \dot{\boldsymbol{\omega}} + \boldsymbol{\omega} \times \left( \mathbf{I}_{\text{sc}} \boldsymbol{\omega} \right) - \boldsymbol{\tau}_{\text{ext}}$$

> [!NOTE]
> **Preliminary Model Formulation (Decision P5-01)**: The core rigid-body inverse dynamics solver (`adcs/rigid_body.py`) evaluates $\mathbf{I}\boldsymbol{\alpha} + \boldsymbol{\omega} \times (\mathbf{I}\boldsymbol{\omega})$. Reaction wheel gyroscopic cross-coupling ($\boldsymbol{\omega} \times \mathbf{H}_{\text{rw}}$) is deliberately omitted in this preliminary engineering model; wheel momentum and RPM are tracked via post-allocation integration.

---

## 2. Environmental Disturbance Torque Models

> [!NOTE]
> **Implemented vs. Planned Models**: The current production solver (`adcs/disturbance.py`) applies user-configured constant and sinusoidal disturbance torques (`DisturbanceConfig`). The analytical Gravity Gradient and Geomagnetic Dipole formulations below represent planned orbital environment extensions for future high-fidelity releases.

### 2.1 Gravity Gradient Torque (Planned Formulation)
Caused by the variation of Earth's gravitational field across the extended satellite geometry:
$$\boldsymbol{\tau}_{\text{gg}} = \frac{3 \mu_{\oplus}}{R^3} \mathbf{c}_3 \times \left( \mathbf{I}_{\text{sc}} \mathbf{c}_3 \right)$$
Where:
* $\mu_{\oplus} = 3.986004418 \times 10^{14}\text{ m}^3/\text{s}^2$ is Earth's gravitational parameter.
* $R = R_{\oplus} + h_{\text{orbit}}$ is the orbital geocentric radius.
* $\mathbf{c}_3$ is the unit vector pointing from the satellite center of mass toward Earth nadir, expressed in the spacecraft body frame.

### 2.2 Residual Magnetic Dipole Torque (Planned Formulation)
Caused by interaction between the spacecraft internal magnetic dipole moment $\mathbf{m}_{\text{res}}$ (unshielded electronics, solar array wiring loops) and Earth's geomagnetic field $\mathbf{B}$:
$$\boldsymbol{\tau}_{\text{mag}} = \mathbf{m}_{\text{res}} \times \mathbf{B}$$
Where:
* $\mathbf{m}_{\text{res}}$ is the spacecraft residual dipole moment (typically $0.01 - 0.5\text{ A}\cdot\text{m}^2$).
* $\mathbf{B}$ is estimated via a tilted eccentric geomagnetic dipole model evaluated at orbital latitude and longitude.

---

## 3. Margin & Actuator Saturation Checking

At each discrete time step $t_k$, the engine performs strict limit checking against hardware limits:

1. **Torque Margin**:
   $$M_{\tau, i}(t_k) = 1.0 - \frac{|\tau_{w, i}(t_k)|}{\tau_{\max, i}}$$
   If $M_{\tau, i} < 0$, an **ACTUATOR_TORQUE_SATURATION** violation is generated.
2. **Momentum Storage Margin**:
   $$M_{H, i}(t_k) = 1.0 - \frac{|h_{w, i}(t_k)|}{H_{\max, i}}$$
   If $M_{H, i} < 0$, a **MOMENTUM_SATURATION** violation is generated, indicating that wheel desaturation (magnetic torquing or RCS thruster firing) is required.
3. **Speed Margin**:
   $$M_{\Omega, i}(t_k) = 1.0 - \frac{|\Omega_{w, i}(t_k)|}{\Omega_{\max, i}}$$

