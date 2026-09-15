---
title: 02. Basic Analysis Workspace
category: User Guide
tags: [basic analysis, workflow, kinematics, ui, quickstart]
summary: Guide to the streamlined Basic Analysis mode, focusing on rapid attitude programming, angle/rate verification, and STK export.
---

# 02. Basic Analysis Workspace

The **Basic Analysis** workspace is designed for rapid trajectory design, mission planning, and preliminary geometry verification. It minimizes visual clutter by focusing strictly on the attitude program, 3D orientation, and primary kinematic curves (angles and rates).

---

## 1. Information Architecture of Basic Mode

To switch to Basic Analysis, select the **Basic Analysis · Análisis Básico** tab in the top workspace bar.

```mermaid
graph TD
    subgraph LeftPane ["Left Panel: Attitude Program"]
        TL[Maneuver Sequence Editor]
        MC[Mission Config & Duration]
        LC[Kinematic Limits]
    end

    subgraph CenterPane ["Center Panel: Kinematic Telemetry"]
        P1[Tab 1: Angles YPR]
        P2[Tab 2: Rates YPR vs Body p/q/r]
        TS[Full-Width Timeline Strip]
    end

    subgraph RightPane ["Right Panel: Visuals & Summary"]
        V3D[Interactive 3D Spacecraft]
        PS[Mission Project Summary]
    end

    LeftPane --> CenterPane
    CenterPane --> RightPane
```

### Key Workspace Features in Basic Mode
1. **Simplified Plot Channels**: Focuses on **Angles (YPR)** and **Rates (Commanded vs. Body)**. High-order acceleration, jerk, and reaction wheel plots are collapsed into Advanced Mode.
2. **Sequential Maneuvers Priority**: The maneuver editor emphasizes sequential chaining, guaranteeing $C^0$ quaternion continuity across maneuver boundaries.
3. **Optimized Screen Layout**: The 3D attitude viewer and timeline strip are positioned to provide instant feedback without requiring manual window resizing.
4. **Direct STK Export**: One-click STK `.a` attitude file creation directly from the toolbar or the playback strip.

---

## 2. Working with the Maneuver List

In the left pane, the **Maneuvers** table manages the temporal sequence of spacecraft actions:
* **Add Maneuver**: Click **+ Add Maneuver** to append a Hold, Slew, or Scan segment.
* **Reorder Segments**: Use **▲ Up** and **▼ Down** buttons to re-sequence maneuvers.
* **Clone Segment**: Click **Duplicate** to clone a selected segment (useful for repeating scan rasters).
* **Remove Segment**: Click **✕ Remove** to delete an unneeded maneuver.

Each maneuver item displays its name, segment type, active axes, duration, and status indicator.

---

## 3. Kinematics Plot Inspection

The central plot panel provides real-time telemetry for the active profile:

### Tab 1: Angles (Yaw, Pitch, Roll)
* **Roll ($\phi$, Red)**: Rotation about the spacecraft body $+X$ axis.
* **Pitch ($\theta$, Green)**: Rotation about the spacecraft body $+Y$ axis.
* **Yaw ($\psi$, Blue)**: Rotation about the spacecraft body $+Z$ axis.
* Checkboxes allow toggling individual axis visibility.
* Discontinuity markers (dotted red vertical lines) highlight any ideal velocity steps that require smoothing.

### Tab 2: Commanded vs. Physical Body Rates
* **Commanded Rates ($\dot{\phi}, \dot{\theta}, \dot{\psi}$)**: Time derivatives of Euler angles with respect to the reference frame.
* **Physical Body Rates ($p, q, r$)**: True angular velocity vectors projected onto the instantaneous rotating body frame:
  $$\begin{bmatrix} p \\ q \\ r \end{bmatrix} = \begin{bmatrix} 1 & 0 & -\sin\theta \\ 0 & \cos\phi & \sin\phi\cos\theta \\ 0 & -\sin\phi & \cos\phi\cos\theta \end{bmatrix} \begin{bmatrix} \dot{\phi} \\ \dot{\theta} \\ \dot{\psi} \end{bmatrix}$$
* The combo box switches seamlessly between Euler angle rates and body-fixed rates.

---

## 4. Timeline Strip & Seeking

At the bottom of the central canvas, the **Timeline Strip** provides a bird's-eye view of mission events:
* **Segment Bands**: Color-coded rectangles represent each maneuver (Hold = Slate, Slew = Emerald, Scan = Purple, Custom = Amber).
* **Current Time Indicator**: A bright vertical bar scrubbed across the timeline in synchrony with the 3D viewer and plot cursors.
* **Click-to-Seek**: Clicking anywhere on the timeline strip immediately positions the playback head to that exact mission timestamp.

---

## 5. When to Transition to Advanced Analysis

You should transition from Basic Analysis to **Advanced Analysis** when:
1. You need to estimate spacecraft moments of inertia ($I_{xx}, I_{yy}, I_{zz}$) from bus and solar array dimensions.
2. You need to size, allocate, or evaluate reaction wheels (RW torque, momentum saturation, speed limits).
3. You need to verify payload line-of-sight pointing errors, settling times, or jitter budgets.
4. You need to evaluate solar panel power generation or battery state-of-charge trade studies.
5. You wish to run automated parameter optimization or Monte Carlo uncertainty studies.

