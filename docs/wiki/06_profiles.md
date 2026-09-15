---
title: 06. Profile Kinematics & S-Curves
category: Mathematical Theory
tags: [profiles, kinematics, s-curve, jerk, quintic, bang-bang, math]
summary: Mathematical formulations, differential equations, and boundary conditions for all kinematic profile generators in STK Attitude Designer.
---

# 06. Profile Kinematics & S-Curves

This chapter details the analytical formulations used to generate position $\theta(t)$, angular rate $\dot{\theta}(t)$, angular acceleration $\ddot{\theta}(t)$, and angular jerk $\theta^{(3)}(t)$ across all supported kinematic profile generators.

---

## 1. Mathematical Comparison Matrix

Let $\tau = t / T \in [0, 1]$ be normalized time, and $\Delta \theta = \theta_1 - \theta_0$ be total angular displacement:

| Profile | Continuity | Peak Rate $\dot{\theta}_{\max}$ | Peak Accel $\ddot{\theta}_{\max}$ | Peak Jerk $j_{\max}$ | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Linear** | $C^0$ | $\frac{\Delta\theta}{T}$ | $\infty$ (Dirac delta) | $\infty$ | Idealized; infinite acceleration at boundaries |
| **Half-Cosine** | $C^1$ | $\frac{\pi}{2}\frac{\Delta\theta}{T} \approx 1.571 \frac{\Delta\theta}{T}$ | $\frac{\pi^2}{2}\frac{\Delta\theta}{T^2} \approx 4.935 \frac{\Delta\theta}{T^2}$ | $\infty$ | Harmonic; smooth rate, discontinuous acceleration |
| **Bang-Bang** | $C^0$ | $2 \frac{\Delta\theta}{T}$ | $4 \frac{\Delta\theta}{T^2}$ | $\infty$ | Time-optimal under pure acceleration limits |
| **Bang-Coast-Bang** | $C^0$ | $\frac{\Delta\theta}{(1-\alpha)T}$ | $\frac{\Delta\theta}{\alpha(1-\alpha)T^2}$ | $\infty$ | Acceleration with coast fraction ($1-2\alpha$) |
| **Quintic (5th Poly)** | $C^2$ | $\frac{15}{8} \frac{\Delta\theta}{T} = 1.875 \frac{\Delta\theta}{T}$ | $\frac{10}{\sqrt{3}} \frac{\Delta\theta}{T^2} \approx 5.774 \frac{\Delta\theta}{T^2}$ | $\frac{60 \Delta\theta}{T^3}$ | Zero rate and acceleration at both boundaries |
| **S-Curve (7-Phase)** | $C^2$ | User-bounded | User-bounded | Strict $j_{\max}$ | Jerk-limited; realistic reaction wheel control |

---

## 2. Analytical Formulations

### 2.1 Linear Profile
$$\theta(\tau) = \theta_0 + \Delta\theta \cdot \tau$$
$$\dot{\theta}(\tau) = \frac{\Delta\theta}{T}$$
$$\ddot{\theta}(\tau) = 0 \quad (\tau \in (0, 1))$$

### 2.2 Half-Cosine Profile
$$\theta(\tau) = \theta_0 + \frac{\Delta\theta}{2} \left[ 1 - \cos(\pi \tau) \right]$$
$$\dot{\theta}(\tau) = \frac{\pi \Delta\theta}{2 T} \sin(\pi \tau)$$
$$\ddot{\theta}(\tau) = \frac{\pi^2 \Delta\theta}{2 T^2} \cos(\pi \tau)$$

### 2.3 Quintic Polynomial Profile
Satisfies 6 boundary conditions: $\theta(0)=\theta_0$, $\theta(1)=\theta_1$, $\dot{\theta}(0)=\dot{\theta}(1)=0$, and $\ddot{\theta}(0)=\ddot{\theta}(1)=0$:
$$\theta(\tau) = \theta_0 + \Delta\theta \left( 10\tau^3 - 15\tau^4 + 6\tau^5 \right)$$
$$\dot{\theta}(\tau) = \frac{\Delta\theta}{T} \left( 30\tau^2 - 60\tau^3 + 30\tau^4 \right)$$
$$\ddot{\theta}(\tau) = \frac{\Delta\theta}{T^2} \left( 60\tau - 180\tau^2 + 120\tau^3 \right)$$
$$\theta^{(3)}(\tau) = \frac{\Delta\theta}{T^3} \left( 60 - 360\tau + 360\tau^2 \right)$$

---

## 3. The 7-Phase Jerk-Limited S-Curve

For high-precision imaging spacecraft, step changes in torque excite flexible solar panel vibrations. The **S-Curve** profile constrains angular jerk to $|j(t)| \le j_{\max}$, producing continuous, piecewise-linear acceleration and smooth velocity transitions.

```mermaid
graph LR
    subgraph AccelPhase ["Acceleration Phase"]
        P1["Phase 1: Jerk = +j_max (Ramp Accel)"] --> P2["Phase 2: Jerk = 0 (Constant Accel)"]
        P2 --> P3["Phase 3: Jerk = -j_max (Ramp Down Accel)"]
    end

    subgraph CoastPhase ["Coast Phase"]
        P4["Phase 4: Jerk = 0, Accel = 0 (Constant Velocity Coast)"]
    end

    subgraph DecelPhase ["Deceleration Phase"]
        P5["Phase 5: Jerk = -j_max (Ramp Decel)"] --> P6["Phase 6: Jerk = 0 (Constant Decel)"]
        P6 --> P7["Phase 7: Jerk = +j_max (Ramp Down Decel)"]
    end

    AccelPhase --> CoastPhase
    CoastPhase --> DecelPhase
```

### Physical Feasibility & Minimum Duration
Given a requested angular excursion $\Delta \theta$, maximum acceleration $a_{\max}$, and maximum jerk $j_{\max}$:
1. **Time to ramp to peak acceleration**:
   $$t_j = \frac{a_{\max}}{j_{\max}}$$
2. **Displacement consumed in acceleration and deceleration ramps**:
   $$\Delta \theta_{\min} = 2 \cdot a_{\max} \cdot t_j^2 = 2 \frac{a_{\max}^3}{j_{\max}^2}$$
3. If the commanded maneuver duration is too short to reach the displacement without exceeding $j_{\max}$ or $a_{\max}$, the solver flags a **Kinematic Infeasibility** error and suggests the minimum physical half-leg time:
   $$T_{\min} = 2 t_j + \frac{|\Delta\theta| - \Delta\theta_{\min}}{a_{\max} \cdot t_j}$$
This mathematical guarantee prevents unphysical trajectory requests from reaching flight software or export files.

