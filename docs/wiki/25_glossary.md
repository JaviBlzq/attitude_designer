---
title: 25. Glossary of Terms & Symbols
category: Reference
tags: [glossary, acronyms, symbols, math, definitions]
summary: Alphabetical glossary of spacecraft attitude determination and control systems (ADCS/AOCS) terminology, acronyms, and mathematical symbols.
---

# 25. Glossary of Terms & Symbols

---

## Acronyms

* **ADCS**: Attitude Determination and Control System. The onboard subsystem responsible for sensing orientation and applying torques.
* **AOCS**: Attitude and Orbit Control System (European terminology synonymous with ADCS).
* **CAD**: Computer-Aided Design.
* **CoM**: Center of Mass.
* **DCM**: Direction Cosine Matrix ($3 \times 3$ orthogonal rotation matrix $\mathbf{R} \in SO(3)$).
* **DoD**: Depth of Discharge. Percentage of battery capacity consumed.
* **ECEF**: Earth-Centered, Earth-Fixed rotating Cartesian reference frame.
* **FMC**: Forward Motion Compensation. Ground-imaging scanning to eliminate optical smear.
* **FOV**: Field of View.
* **GNC**: Guidance, Navigation, and Control.
* **LEO**: Low Earth Orbit ($160 - 2000\text{ km}$ altitude).
* **LOS**: Line of Sight.
* **MPPT**: Maximum Power Point Tracking.
* **ODE**: Ordinary Differential Equation.
* **QPA**: Qt Platform Abstraction (`windows`, `offscreen`, `xcb`, `cocoa`).
* **RIC**: Radial, In-track, Cross-track satellite orbital frame.
* **RW**: Reaction Wheel.
* **SGP4**: Simplified General Perturbations 4, the standard TLE propagation model.
* **SoC**: State of Charge. Normalized percentage of available battery energy storage ($0 - 100\%$).
* **STK**: Systems Tool Kit (commercial astrodynamics software by Ansys/AGI).
* **TEME**: True Equator, Mean Equinox, the native output frame of SGP4.
* **TLE**: Two-Line Element set containing mean orbital elements for SGP4.
* **VVLH**: Vehicle Velocity Local Horizontal orbital frame used as the mission attitude reference.
* **WGS84**: World Geodetic System 1984 reference ellipsoid used for Earth geometry.
* **YPR**: Yaw, Pitch, Roll Euler rotation sequence.

---

## Mathematical Symbols

| Symbol | Definition | SI Units |
| :--- | :--- | :--- |
| $\mathbf{q} = [q_1, q_2, q_3, q_4]^T$ | Unit attitude quaternion ($q_4$ scalar) | Dimensionless |
| $\phi, \theta, \psi$ | Roll, Pitch, and Yaw Euler angles | $\text{rad}$ or $\text{deg}$ |
| $\dot{\phi}, \dot{\theta}, \dot{\psi}$ | Commanded Euler angle rates | $\text{rad/s}$ or $\text{deg/s}$ |
| $\boldsymbol{\omega} = [p, q, r]^T$ | Physical angular velocity in body frame | $\text{rad/s}$ or $\text{deg/s}$ |
| $\dot{\boldsymbol{\omega}} = [\dot{p}, \dot{q}, \dot{r}]^T$ | Physical angular acceleration in body frame | $\text{rad/s}^2$ or $\text{deg/s}^2$ |
| $j$ | Angular jerk (time derivative of acceleration) | $\text{rad/s}^3$ or $\text{deg/s}^3$ |
| $\mathbf{I}_{\text{sc}}$ | Spacecraft inertia tensor | $\text{kg}\cdot\text{m}^2$ |
| $\boldsymbol{\tau}_{\text{body}}$ | Control torque exerted on spacecraft body | $\text{N}\cdot\text{m}$ |
| $\boldsymbol{\tau}_{\text{ext}}$ | External disturbance torques (gravity, magnetic) | $\text{N}\cdot\text{m}$ |
| $\mathbf{W}$ | Reaction wheel mounting configuration matrix ($3 \times N$) | Dimensionless |
| $\mathbf{W}^+$ | Moore-Penrose pseudo-inverse of $\mathbf{W}$ | Dimensionless |
| $\mathbf{a}_i$ | Unit spin axis vector of reaction wheel $i$ | Dimensionless |
| $\tau_{w, i}$ | Internal motor torque on reaction wheel $i$ | $\text{N}\cdot\text{m}$ |
| $h_{w, i}$ | Angular momentum stored in reaction wheel $i$ | $\text{N}\cdot\text{m}\cdot\text{s}$ |
| $\mathbf{H}_{\text{rw}}$ | Total reaction wheel cluster angular momentum vector | $\text{N}\cdot\text{m}\cdot\text{s}$ |
| $\Omega_{w, i}$ | Spin speed of reaction wheel $i$ | $\text{rad/s}$ or $\text{rpm}$ |
| $J_w$ | Axial rotor inertia of reaction wheel | $\text{kg}\cdot\text{m}^2$ |
| $\beta$ | Reaction wheel pyramid cant angle | $\text{deg}$ |
| $\mathbf{b}_{\text{body}}$ | Unit instrument boresight vector | Dimensionless |
| $\mathbf{n}_{\text{sa}}$ | Unit solar array outward normal vector | Dimensionless |
| $\eta_{\cos}$ | Solar panel cosine illumination efficiency | Dimensionless ($0 - 1$) |
| $E_{\text{batt}}$ | Battery stored electrical energy | $\text{W}\cdot\text{h}$ |
