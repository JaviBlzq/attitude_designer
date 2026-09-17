---
title: Forward Motion Compensation (FMC / IMC)
category: Mission Geometry
tags: [fmc, imc, slowdown, ground-lock, pointing-law, dwell, adcs, v4]
summary: Physical principles, operational modes, vector pointing law, and attitude composition of Forward Motion Compensation in v4.
---

# Forward Motion Compensation (FMC)

## 1. Physical Motivation & Mission Need

High-resolution optical payloads (sub-meter panchromatic, hyperspectral, and thermal infrared) require sufficient photon integration time to achieve acceptable Signal-to-Noise Ratio (SNR). At orbital ground speeds of $\approx 7.04\text{ km/s}$, pixel dwell times are often limited to tens of microseconds, inducing severe motion blur in low-light conditions.

By pitching the spacecraft or sensor backward during the imaging pass ($\dot{\theta}_{\text{pitch}} < 0$), the apparent ground velocity of the footprint is slowed or held stationary, multiplying integration time by $2\times$ to $10\times$.

```mermaid
graph LR
    A[Satellite along-track motion] -->|Pitch-Back Maneuver| B[Footprint Velocity Reduced]
    B --> C[Extended Integration Time / Higher SNR]
    C --> D[Sub-Meter Imaging without Smearing]
```

---

## 2. FMC Operating Modes

`STK Attitude Designer v4` formalizes FMC through a unified, physics-grounded pointing law with three modes:

| Mode | Slowdown Parameter $s$ | Desired Ground Speed $v_{\text{des}}$ | Physical Operation |
|:---|:---|:---|:---|
| **Off** | $s = 0.0$ | $v_{\text{nom}}(t)$ | Nominal orbital pushbroom motion ($7.04\text{ km/s}$). |
| **Slowdown Factor** | $0.0 < s < 1.0$ | $(1 - s) v_{\text{nom}}(t)$ | Footprint advances at fraction $(1-s)$ of nominal speed. |
| **Ground Lock** | $s = 1.0$ | $0.000\text{ m/s}$ | Footprint holds stationary on the initial ground intercept point. |

### 2.1 The 70% Slowdown Example ($s = 0.70$)
At $h = 561\text{ km}$ SSO:
- Nominal speed: $v_{\text{nom}} \approx 7.04\text{ km/s}$
- Desired ground speed: $v_{\text{des}} = (1 - 0.70) \times 7.04 = 2.11\text{ km/s}$
- Optical dwell multiplier: $\frac{1}{1 - s} = 3.33\times$

---

## 3. Quintic Minimum-Jerk Ramp Smoothing

Abruptly starting FMC causes infinite angular acceleration spikes and reaction wheel torque saturation. v4 enforces a quintic $C^2$ continuous S-curve transition ramp across duration $t_{\text{ramp}}$:
$$\sigma(u) = 10u^3 - 15u^4 + 6u^5 \quad \text{where } u = \frac{t - t_{\text{start}}}{t_{\text{ramp}}}$$
- $\dot{\sigma}(0) = \dot{\sigma}(1) = 0$
- $\ddot{\sigma}(0) = \ddot{\sigma}(1) = 0$

Peak angular acceleration during ramp is bounded to $\ddot{\theta}_{\max} \le 0.0075\text{ rad/s}^2$ ($0.43^\circ/\text{s}^2$), keeping peak torque demand below $35\text{ mN}\cdot\text{m}$.

---

## 4. Vector Pointing Law & Attitude Composition

1. Evaluates desired ground intercept $\mathbf{p}_{\text{des}}(t)$ by scaling nominal along-track tangent velocity by $(1 - s_{\text{eff}})$.
2. Derives desired line-of-sight vector in ECEF:
   $$\hat{\mathbf{u}}_{\text{los, ECEF}}(t) = \frac{\mathbf{p}_{\text{des}}(t) - \mathbf{s}_{\text{sat}}(t)}{\|\mathbf{p}_{\text{des}}(t) - \mathbf{s}_{\text{sat}}(t)\|}$$
3. Projects into programmed body coordinates and solves minimal rotation matrix $\mathbf{D}_{\text{body}}$.
4. Composes attitude:
   $$\mathbf{R}_{\text{final}}(t) = \mathbf{R}_{\text{prog}}(t) \, \mathbf{D}_{\text{body}}(t)$$

*Key Result*: A cross-track Roll scan ($\pm 6.0^\circ$) is fully preserved during FMC Slowdown, sweeping laterally while along-track motion is reduced!
