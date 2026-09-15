---
title: 16. Plots, Telemetry & Result Panels
category: Visualization
tags: [plots, matplotlib, blitting, telemetry, cursor, channels, limits]
summary: Guide to the multi-tab Matplotlib plotting system, hardware-accelerated blitting cursor updates, channel controls, and engineering limit lines.
---

# 16. Plots, Telemetry & Result Panels

STK Attitude Designer embeds a high-performance Matplotlib visualization engine that renders synchronized multi-axis engineering telemetry alongside the 3D attitude viewer.

---

## 1. Plot Organization & Tab Layout

Telemetry curves are partitioned into dedicated tabs across both the primary **Kinematics Plot Panel** and the **ADCS Engineering Panel**:

```mermaid
graph TD
    subgraph BasicPlots ["Primary Kinematics Tabs"]
        T1["Tab 1: Angles (Roll, Pitch, Yaw)"]
        T2["Tab 2: Rates (Commanded vs Body p/q/r)"]
        T3["Tab 3: Accelerations (Body vs Commanded)"]
        T4["Tab 4: Jerk (Body Kinematic Jerk)"]
    end

    subgraph AdcsPlots ["ADCS Engineering Tabs"]
        A1["Tab 1: Required Body Torques (tau_x, tau_y, tau_z)"]
        A2["Tab 2: Reaction Wheel Torques (Per Wheel)"]
        A3["Tab 3: Reaction Wheel Stored Momentum (h_i)"]
        A4["Tab 4: Reaction Wheel Spin Speeds (RPM)"]
        A5["Tab 5: Payload Off-Nadir & Usability Window"]
        A6["Tab 6: Solar Cosine Efficiency & Battery SoC"]
    end
```

---

## 2. Channel Controls & Visual Customization

At the top of the plot panel, interactive controls configure the active display:

* **Channel Checkboxes**:
  * **Roll / p / X (Red)**: Toggle visibility of the spacecraft $X$-axis response.
  * **Pitch / q / Y (Green)**: Toggle visibility of the spacecraft $Y$-axis response.
  * **Yaw / r / Z (Blue)**: Toggle visibility of the spacecraft $Z$-axis response.
* **Rate Mode Combo Box**:
  * `Commanded YPR Rates`: Plots Euler angle derivatives $(\dot{\phi}, \dot{\theta}, \dot{\psi})$.
  * `Physical Body Rates (p/q/r)`: Plots true angular velocity components in the body frame.
* **Limit Lines**: Dashed red horizontal lines display user-configured hardware thresholds (e.g., $1.5^\circ/\text{s}$ body rate limit).
* **Event Markers**:
  * **Red Dotted Vertical Lines**: Ideal derivative discontinuities ($C^1$ jumps).
  * **Purple Dashed Lines**: Scan direction reversal points.
  * **Grey Dotted Lines**: Maneuver boundary transition points.

---

## 3. High-Performance Animated Blitting Cursor

During playback or manual time slider scrubbing, redrawing all plot curves at 30+ FPS would cause severe CPU overhead. The application implements **Matplotlib Blitting**:

```mermaid
sequenceDiagram
    participant UI as User / Playback
    participant Canvas as FigureCanvasQTAgg
    participant Background as Cached Pixel Buffer
    participant Cursor as Animated Cursor Line

    Note over Canvas,Background: First Paint (draw_event)
    Canvas->>Background: copy_from_bbox(ax.bbox)
    Note over Background: Background cached without cursor

    loop Playback Scrubbing (30 FPS)
        UI->>Canvas: set_time(t)
        Canvas->>Background: restore_region(background)
        Canvas->>Cursor: set_xdata(t, t)
        Canvas->>Cursor: draw_artist(cursor)
        Canvas->>Canvas: blit(ax.bbox)
    end
```

1. **Initial Draw**: When a plot tab renders, the full background (grid, curves, legends, axes) is rendered to an off-screen pixel buffer.
2. **Background Caching**: The clean background is cached via `canvas.copy_from_bbox(ax.bbox)`.
3. **Real-time Scrubbing**: As time advances, `set_time(value)`:
   * Restores the clean background buffer (`restore_region`).
   * Shifts the vertical cursor line to the current timestamp.
   * Draws only the cursor line (`ax.draw_artist`).
   * Blits only the axis bounding box (`canvas.blit`).
This decouples plot scrubbing performance from dataset size, delivering instantaneous 60 FPS response even with 50,000+ simulation points.

