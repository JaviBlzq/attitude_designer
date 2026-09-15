---
title: 04. Attitude Programming & Timeline
category: Concepts
tags: [timeline, programming, sequential, continuity, segments]
summary: In-depth guide to attitude programming logic, sequential maneuver chaining, boundary condition continuity, and the timeline resolution engine.
---

# 04. Attitude Programming & Timeline

STK Attitude Designer provides an intuitive, robust framework for sequencing complex spacecraft attitude operations. This chapter describes how timelines are constructed, how boundary conditions are enforced, and how maneuvers are resolved into time-series trajectories.

---

## 1. Programming Modes

The application supports two distinct timeline composition modes:

```mermaid
graph TD
    subgraph Sequential ["1. Sequential Program Mode (Recommended)"]
        S1["Maneuver 1: Hold (0 -> 60s)"] -->|Final Attitude becomes Initial Attitude| S2["Maneuver 2: Slew (60 -> 90s)"]
        S2 -->|Final Attitude becomes Initial Attitude| S3["Maneuver 3: Scan (90 -> 210s)"]
    end

    subgraph Legacy ["2. Legacy Absolute Mode (Preserved)"]
        L1["Maneuver 1: Start=0s, Dur=60s"]
        L2["Maneuver 2: Start=60s, Dur=30s"]
        L3["Maneuver 3: Start=90s, Dur=120s"]
    end
```

### Sequential Mode (`ProgramMode.SEQUENTIAL`)
* **Default and Recommended**: Each maneuver in the list begins at the exact second the preceding maneuver ends ($t_{\text{start}, i} = t_{\text{end}, i-1}$).
* **Automatic Continuity**: The initial attitude $[\phi_0, \theta_0, \psi_0]$ of maneuver $i$ is automatically bound to the final attitude of maneuver $i-1$. This prevents artificial attitude steps across boundaries.
* **Simple Editing**: Adjusting the duration of an early maneuver shifts all subsequent maneuvers automatically without creating accidental temporal gaps or overlapping conflicts.

### Legacy Absolute Mode (`ProgramMode.ABSOLUTE`)
* Preserved for backward compatibility with legacy project files and scripts.
* Each maneuver defines its own explicit `start_time_s`.
* If a gap exists between two maneuvers, the engine inserts a passive inertial hold spanning the interval.
* If two maneuvers overlap in time on the same axis, the validation engine flags a **TIMELINE_OVERLAP** error.

---

## 2. Boundary Condition Enforcement ($C^0, C^1, C^2$)

In physical spacecraft operations, discontinuous attitude commands can saturate actuators or excite structural flexible modes. STK Attitude Designer categorizes continuity levels across maneuver boundaries:

| Continuity | Mathematical Definition | Physical Meaning | Flagged Severity |
| :--- | :--- | :--- | :--- |
| **$C^0$ Discontinuity** | $\lim_{t \to t_b^-} \mathbf{q}(t) \ne \lim_{t \to t_b^+} \mathbf{q}(t)$ | Instantaneous orientation jump (teleportation) | **ERROR** (Blocks Export) |
| **$C^1$ Discontinuity** | $\lim_{t \to t_b^-} \boldsymbol{\omega}(t) \ne \lim_{t \to t_b^+} \boldsymbol{\omega}(t)$ | Step jump in angular velocity (infinite acceleration) | **WARNING** (Ideal Profile) |
| **$C^2$ Discontinuity** | $\lim_{t \to t_b^-} \dot{\boldsymbol{\omega}}(t) \ne \lim_{t \to t_b^+} \dot{\boldsymbol{\omega}}(t)$ | Step jump in torque/acceleration (infinite jerk) | **INFO** / Handled by S-Curves |

* **Ideal Discontinuity Markers**: When a linear or bang-bang profile contains step changes in velocity, the timeline engine inserts `EventType.IDEAL_DISCONTINUITY` markers, visible as red dotted lines in the plots panel.
* **Smooth S-Curve Chaining**: By configuring maneuvers with **S-Curve** or **Quintic** profiles, acceleration and jerk remain strictly bounded, guaranteeing $C^2$ smoothness throughout the mission.

---

## 3. Timeline Strip & Inspector

The UI provides two complementary representations of the attitude timeline:

### 1. The Timeline Strip
Located directly beneath the main plots, the timeline strip displays the entire mission horizon horizontally:
* Colored blocks represent active segments:
  * **Slate Blue**: Hold maneuvers.
  * **Emerald Green**: Slew maneuvers.
  * **Amethyst Purple**: Scan maneuvers.
  * **Amber**: Custom tabular maneuvers.
* Hovering over any block displays a tooltip with maneuver name, active axis, time span, and target angles.
* Clicking seeks the playback head immediately.

### 2. The Maneuver Inspector
Located in the bottom-left pane, the **Maneuver Inspector** provides detailed kinematic readouts for the currently selected maneuver:
* Total integrated rotational angle ($\Delta \theta$).
* Peak commanded angular rate ($\dot{\theta}_{\max}$).
* Peak physical body rates ($p_{\max}, q_{\max}, r_{\max}$).
* Duration and sample count.

---

## 4. Scenario Duration & Terminal Padding

* The overall mission scenario duration $T_{\text{scenario}}$ is configured in the **Mission Panel**.
* If the cumulative duration of all sequential maneuvers is less than $T_{\text{scenario}}$, the engine automatically appends a terminal **Hold** maneuver maintaining the final commanded attitude until $t = T_{\text{scenario}}$.
* If the maneuvers exceed $T_{\text{scenario}}$, a warning banner alerts the user, and the simulation duration is automatically extended to encompass all defined maneuvers.

