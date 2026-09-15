---
title: 11. Payload & Usability Analysis
category: Mission Sizing
tags: [payload, pointing, boresight, settling time, jitter, usability, off-nadir]
summary: Algorithms for instrument boresight line-of-sight analysis, off-nadir angles, post-slew settling time detection, and payload imaging availability.
---

# 11. Payload & Usability Analysis

The ultimate goal of attitude maneuvers is usually to position a scientific payload (optical telescope, synthetic aperture radar, hyperspectral scanner, communication antenna) toward an Earth or celestial target with high stability.

---

## 1. Line-of-Sight & Off-Nadir Tracking

Let $\mathbf{b}_{\text{body}} \in \mathbb{R}^3$ be the payload unit boresight vector defined in spacecraft body coordinates (e.g., $[0, 0, 1]^T$ for $+Z$).

```mermaid
graph TD
    B["Body Boresight: b_body"] --> R["Rotation Matrix: R(t)"]
    R --> BI["Inertial Boresight: b_inertial(t) = R^T * b_body"]
    BI --> NADIR["Target Nadir Vector: n_target(t)"]
    NADIR --> ANG["Off-Nadir Pointing Angle: eta(t) = arccos(b_inertial . n_target)"]
    ANG --> USAB{"Compare with FOV: eta(t) <= FieldOfView / 2"}
```

At each time step $t$, the inertial boresight vector $\mathbf{b}_{\text{ref}}(t)$ is transformed into the reference frame:
$$\mathbf{b}_{\text{ref}}(t) = \mathbf{R}_{\text{b2r}}(t) \cdot \mathbf{b}_{\text{body}}$$

The instantaneous **Off-Nadir Pointing Angle** $\eta(t)$ from local vertical $\mathbf{n}_{\text{nadir}}$ is:
$$\eta(t) = \arccos\left( \mathbf{b}_{\text{ref}}(t) \cdot \mathbf{n}_{\text{nadir}}(t) \right)$$

---

## 2. Post-Slew Settling Time Detection

When a satellite completes an aggressive slew or scan turnaround, residual flexible mode vibrations and actuator control transients prevent immediate optical exposure. The payload requires a **settling period** to satisfy pointing stability and line-of-sight rate thresholds:

### Settling Criteria
The payload is declared **Settled and Usable** at time $t$ if and only if:
1. **Pointing Stability**: The boresight pointing error $\epsilon_{\text{ptg}}(t)$ satisfies:
   $$\epsilon_{\text{ptg}}(t) \le \epsilon_{\text{max\_usable}}$$
2. **Angular Rate (Smear Control)**: The transverse line-of-sight angular rate satisfies:
   $$\|\boldsymbol{\omega}_{\perp}(t)\|_2 = \left\| \boldsymbol{\omega}(t) - (\boldsymbol{\omega}(t) \cdot \mathbf{b}_{\text{body}}) \mathbf{b}_{\text{body}} \right\|_2 \le \dot{\theta}_{\text{max\_smear}}$$
3. **Jitter Window**: Both criteria must hold continuously for a user-specified settling persistence window $T_{\text{settle\_win}}$ (typically $1.0 - 5.0\text{ s}$).

```mermaid
sequenceDiagram
    participant Slew as Slew Maneuver
    participant Dynamics as Spacecraft Rates
    participant Payload as Payload Status

    Note over Slew,Dynamics: Slew Phase (High Body Rates)
    Slew->>Dynamics: Rates exceed 2 deg/s
    Payload-->>Payload: Status: INACTIVE (Slewing)
    
    Note over Slew,Dynamics: Maneuver Reaches Target Angle
    Dynamics->>Dynamics: Rates damp below smear limit (0.01 deg/s)
    Note over Dynamics,Payload: Settling Timer Running (T_win = 3.0s)
    Dynamics->>Payload: Stable continuously for 3.0s
    Payload-->>Payload: Status: SETTLED & USABLE (Imaging Active)
```

---

## 3. High-Frequency Jitter Proxy

While preliminary ADCS does not include finite-element structural flexible body modes, it calculates an analytical **Jitter Proxy Metric** $\sigma_{\text{jitter}}(t)$ derived from reaction wheel rotor static and dynamic unbalance harmonics:
$$\sigma_{\text{jitter}}(t) \propto \sum_{i=1}^N \left( U_s \Omega_{w,i}^2(t) + U_d \Omega_{w,i}^2(t) \right)$$
Where:
* $U_s$ is the wheel static unbalance ($\text{g}\cdot\text{mm}$).
* $U_d$ is the wheel dynamic unbalance ($\text{g}\cdot\text{mm}^2$).
* $\Omega_{w,i}(t)$ is the instantaneous spin speed of wheel $i$.

This proxy alerts designers to wheel spin speed regimes that may degrade camera resolution or interferometry baselines.

---

## 4. Usability Duty Cycle Metrics

In the **Payload Panel**, the application displays key mission usability figures of merit:
* **Total Usable Imaging Time ($T_{\text{usable}}$)**: Total cumulative seconds during which the payload was settled and pointed within target angular tolerance.
* **Duty Cycle ($\%$):
  $$\text{Duty Cycle} = \frac{T_{\text{usable}}}{T_{\text{mission}}} \times 100\%$$
* **Number of Settling Transitions**: Count of post-slew stabilization events.

