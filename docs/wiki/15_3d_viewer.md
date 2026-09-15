---
title: 15. Interactive 3D Attitude Viewer
category: Visualization
tags: [3d viewer, pyvista, vtk, camera, body frame, reference frame, animation]
summary: Operation, controls, camera manipulation, vector overlays, and rendering architecture of the PyVistaQt 3D attitude viewer.
---

# 15. Interactive 3D Attitude Viewer

The **Attitude Viewer** provides interactive, 3D visualization of the spacecraft reorienting in real time relative to an inertial reference coordinate system.

```mermaid
graph LR
    SUB["Attitude Solution: q(t), R(t)"] --> PV["PyVistaQt / VTK Render Pipeline"]
    MESH["Spacecraft CAD Mesh Actor"] --> PV
    AXES["Body & Ref Axes Actors"] --> PV
    RW["Reaction Wheel Arrow Actors"] --> PV
    CONE["Payload Boresight Cone Actor"] --> PV
    PV --> SCREEN["Hardware Accelerated OpenGL Viewport"]
```

---

## 1. Camera Navigation & Viewport Controls

The 3D viewer is driven by VTK's trackball camera model:

* **Rotate / Orbit**: Left-click and drag anywhere within the 3D viewport to orbit around the spacecraft center of mass.
* **Pan**: Shift + Left-click and drag (or Middle-click and drag) to translate the camera focus point.
* **Zoom**: Right-click and drag up/down, or scroll the mouse wheel to zoom in and out smoothly.
* **Reset Camera**: Under the **View** menu, select **Reset Layout** or double-click within the viewport to re-center the spacecraft.

---

## 2. Dynamic Visual Overlays

The viewer dynamically transforms and updates multiple scientific actors during simulation playback:

### 1. Spacecraft Body Coordinate Triad
* Anchored at the satellite center of mass.
* **Red Vector**: $+X_{\text{body}}$ (Roll axis).
* **Green Vector**: $+Y_{\text{body}}$ (Pitch axis).
* **Blue Vector**: $+Z_{\text{body}}$ (Yaw axis).
* Rotates instantaneously according to the direction cosine matrix $\mathbf{R}_{\text{b2r}}(t)$.

### 2. Inertial Reference Coordinate Triad
* Fixed at the scene origin, providing a clear reference benchmark against which attitude angles are visually judged.

### 3. Payload Boresight Cone
* Rendered as an illuminated cyan conical projection pointing along $\mathbf{b}_{\text{body}}$.
* Allows visual verification of Earth nadir sweeps, cross-track pushbroom scanning, and star tracker avoidance zones.

### 4. Reaction Wheel Spin Axes & Momentum Vectors
* Each enabled reaction wheel is represented by a 3D arrow oriented along its mounting axis $\mathbf{a}_i$.
* Arrow length dynamically scales proportional to wheel spin speed $\Omega_{w,i}(t)$, providing instant visual awareness of which wheels are absorbing momentum.

---

## 3. Playback Synchronization & High-FPS Scrubbing

The 3D viewer is synchronized with the main simulation clock via Qt signals:
* **Playback Controller**: Emits `time_changed(float)` ticks at the configured preview framerate (default: 30 FPS).
* **Slider Scrubbing**: Dragging the bottom slider instantly updates the 3D actor orientation without lag or stutter.
* **Orientation Transformation**:
  $$\mathbf{R}_{\text{b2r}} = \begin{bmatrix} 1 - 2(q_2^2 + q_3^2) & 2(q_1 q_2 - q_3 q_4) & 2(q_1 q_3 + q_2 q_4) \\ 2(q_1 q_2 + q_3 q_4) & 1 - 2(q_1^2 + q_3^2) & 2(q_2 q_3 - q_1 q_4) \\ 2(q_1 q_3 - q_2 q_4) & 2(q_2 q_3 + q_1 q_4) & 1 - 2(q_1^2 + q_2^2) \end{bmatrix}$$
  This exact matrix is passed to VTK's `vtkTransform` to orient the CAD actor at every visual frame.

