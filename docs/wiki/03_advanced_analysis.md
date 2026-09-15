---
title: 03. Advanced Analysis Workspace
category: User Guide
tags: [advanced analysis, adcs, reaction wheels, inertia, power, optimization]
summary: Guide to the Advanced Analysis workspace, covering preliminary ADCS sizing, actuator dynamics, payload usability, power trade studies, optimization, and Monte Carlo runs.
---

# 03. Advanced Analysis Workspace

The **Advanced Analysis** workspace expands STK Attitude Designer from a pure kinematic trajectory authoring tool into a full preliminary Attitude Determination and Control System (ADCS/AOCS) engineering suite.

---

## 1. Enabling Preliminary ADCS Fidelity

To unlock the full physical analysis pipeline:
1. In the top workspace bar, click the **Advanced Analysis · Análisis Avanzado** tab.
2. Ensure the **Calculation Scope** dropdown is set to **Preliminary ADCS** (rather than Kinematics only).

```mermaid
flowchart TD
    K[Kinematics: Attitude & Rates] --> RB[Rigid Body Torques: tau_body]
    DIST[Disturbance Torques: Gravity & Mag] --> RB
    RB --> ALLOC[Wheel Allocation: Moore-Penrose]
    ALLOC --> DYN[Actuator Dynamics: Torques, Momentum, Speed]
    DYN --> USAB[Payload Usability & Jitter Window]
    K --> POW[Power Proxy: Cosine Efficiency & Battery SoC]
    DYN --> STUDY[Optimization & Monte Carlo Studies]
```

When Preliminary ADCS is enabled, every attitude profile modification triggers a deterministic physical calculation pass evaluated across the entire simulation time horizon.

---

## 2. Advanced Subsystem Panels

In Advanced Mode, the left and central workspaces reveal specialized engineering tabs:

### 1. Mass, Geometry & Inertia Panel
* **Estimation Mode (Analytical)**: Computes the 3x3 inertia tensor $\mathbf{I}$ from spacecraft dry mass, bus bounding box ($L_x, L_y, L_z$), solar array dimensions, and yoke offsets using parallel-axis theorem formulations.
* **Manual Mode (Direct Matrix)**: Allows direct entry of $I_{xx}, I_{yy}, I_{zz}, I_{xy}, I_{xz}, I_{yz}$ for high-fidelity CAD imports.
* **Instant Verification**: Dynamically updates the 3D viewer wireframe box and calculates principal inertia axes.

### 2. Reaction Wheels & Actuator Allocation
* **Wheel Architecture**: Choose from a 4-Wheel Pyramid, Orthogonal 3-Axis, or fully customized wheel geometries with arbitrary unit spin vectors $\mathbf{a}_i$.
* **Hardware Thresholds**: Configure per-wheel maximum torque $\tau_{\max}$ [$\text{N}\cdot\text{m}$], angular momentum storage $H_{\max}$ [$\text{N}\cdot\text{m}\cdot\text{s}$], and maximum spin speed $\Omega_{\max}$ [$\text{rpm}$].
* **Failure Tolerance Diagnostics**: Toggle individual wheels online/offline. The system computes the allocation rank, condition number $\kappa(\mathbf{W})$, and updates a real-time **3-Axis Controllability Banner**.

### 3. Payload & Target Usability
* **Boresight Line-of-Sight**: Tracks the angle between the instrument boresight vector (default $+Z$) and the nominal nadir or target vector.
* **Settling Window Detection**: Automatically detects when angular rates and pointing jitter damp within payload imaging thresholds after slew maneuvers.
* **Payload Duty Cycle**: Quantifies the percentage of mission time during which the payload meets pointing stability requirements.

### 4. Power Proxy & Energy Storage
* **Solar Illumination Efficiency**: Computes the dot product between the solar array normal vector $\mathbf{n}_{\text{sa}}$ and the Sun direction vector $\mathbf{s}$, calculating the effective cosine collection area.
* **Proxy Battery State of Charge (SoC)**: Integrates solar generation minus platform base load power to highlight potential energy depletion during prolonged non-sun-pointing maneuvers.

---

## 3. Engineering Studies & Tradeoff Engines

Advanced mode includes two automated numerical study tools located in the dedicated **Studies** tab:

### Automated Maneuver Optimization
* Bounded search (Golden-Section) to find optimal maneuver parameters.
* **Objectives**:
  1. *Minimize Slew Time*: Finds the fastest feasible slew duration without exceeding wheel torque or body acceleration limits.
  2. *Maximize Scan Rate*: Maximizes the cross-track or along-track ground sweep speed while staying within reaction wheel momentum margins.
  3. *Maximize Number of Cycles*: Optimizes scan frequency for periodic imaging.
* One-click **Apply Optimization** commits the optimal solution directly back to the project document.

### Monte Carlo Uncertainty Propagation
* Propagates random statistical perturbations across:
  * Spacecraft mass and inertia matrix ($\pm 5\%$ to $\pm 20\%$).
  * Reaction wheel mounting misalignment angles.
  * Reaction wheel bearing friction and motor torque constants.
* Evaluates $N = 10$ to $N = 500$ realizations and generates statistical distributions of peak torque, peak momentum, and payload availability yield.

---

## 4. Advanced Export Formats

In addition to the standard STK `.a` attitude file, Advanced Mode provides comprehensive engineering deliverables:
* **ADCS Time-Series CSV**: Timestamped CSV containing required body torque, individual wheel torques, wheel speeds, wheel angular momentums, power, and payload pointing error.
* **ADCS Summary JSON**: Structured machine-readable file containing peak values, actuator saturation events, failure flags, and duty cycles.
* **Markdown Engineering Report**: Formatted documentation summary ready for mission design reviews (CDR/PDR).

