---
title: 26. Frequently Asked Questions (FAQ)
category: Reference
tags: [faq, questions, answers, support, conventions]
summary: Frequently asked questions regarding attitude modeling, reaction wheel sizing, STK export compliance, and application troubleshooting.
---

# 26. Frequently Asked Questions (FAQ)

---

### Q1: Why does STK show my satellite pointing backwards when I import the `.a` file?
**Answer**: This is almost always caused by an alignment difference between your CAD mesh and the flight dynamics body axes. In STK, $+Z$ is typically the sensor boresight. Check **View -> Model Alignment…** in STK Attitude Designer and apply a $+180^\circ$ yaw or pitch rotation offset if your model orientation is inverted.

---

### Q2: Why are commanded Euler rates different from physical body rates ($p, q, r$)?
**Answer**: Euler angles are non-orthogonal intermediate rotations. When multiple axes rotate at once, rotating intermediate frames transport the remaining axes, coupling Euler angle rates $(\dot{\phi}, \dot{\theta}, \dot{\psi})$ into non-diagonal body rates $(p, q, r)$. STK Attitude Designer calculates true body rates using the exact $SO(3)$ Lie algebra matrix logarithm:
$$\boldsymbol{\omega}_{\times} = \frac{1}{\Delta t} \log\left( \mathbf{R}(t_{k+1}) \mathbf{R}^T(t_k) \right)$$
See [21. Scientific Conventions](21_scientific_conventions.md) for full mathematical derivations.

---

### Q3: Why does my S-Curve scan show a "Kinematic Infeasibility" error?
**Answer**: A jerk-limited S-curve requires a minimum physical duration to ramp acceleration up, hold peak rate, and ramp down without exceeding the configured maximum jerk limit $j_{\max}$ and acceleration limit $a_{\max}$. If you ask for a large angle sweep (e.g. $\pm 30^\circ$) over too short a time (e.g. 10 seconds), no continuous jerk-bounded profile physically exists. Increase the duration or relax the jerk limits in the Maneuver Editor.

---

### Q4: How do I know if my reaction wheels are large enough for the mission?
**Answer**: Enable **Preliminary ADCS** in the Advanced Analysis workspace. Observe the **Reaction Wheels** telemetry tabs:
1. **Torque Tab**: Peak wheel torque must remain below $\tau_{\max}$ (default: $0.2\text{ N}\cdot\text{m}$).
2. **Momentum Tab**: Peak accumulated momentum must remain below $H_{\max}$ (default: $4.0\text{ N}\cdot\text{m}\cdot\text{s}$).
3. **Speed Tab**: Wheel spin speed must stay below $\Omega_{\max}$ (default: $6000\text{ rpm}$).
If violations appear on the status badge, either increase the maneuver duration or increase the wheel sizing parameters.

---

### Q5: Can I export attitude profiles if there is a warning badge?
**Answer**: Yes! **Warnings (Amber)** represent physical cautions (such as an ideal velocity step or minor torque limit exceedance) but do not indicate corrupted mathematics. The exporter will permit saving with an informational notice. However, if an **Error (Red)** is present (such as an attitude step discontinuity, underactuated cluster, or unphysical duration), export is strictly blocked to protect downstream flight systems.

---

### Q6: How do I run the interactive local HTML wiki on my machine?
**Answer**: Run the bundled helper script:
```powershell
python scripts/serve_wiki.py
```
This automatically launches MkDocs and opens `http://127.0.0.1:8000` in your web browser with instantaneous search, navigation trees, and dark/light mode toggles.

