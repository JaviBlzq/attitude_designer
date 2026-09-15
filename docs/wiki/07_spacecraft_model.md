---
title: 07. Spacecraft 3D Model & Alignment
category: Modeling
tags: [3d model, mesh, obj, stl, gltf, alignment, boresight]
summary: How to load custom 3D spacecraft CAD meshes, configure Euler alignment offsets, set up the default CubeSat model, and define instrument boresight vectors.
---

# 07. Spacecraft 3D Model & Alignment

STK Attitude Designer integrates real-time hardware-accelerated 3D rendering (powered by PyVista and VTK) to allow engineers to visually confirm that attitude commands, boresight pointing, and reaction wheel vectors align with the physical spacecraft structure.

---

## 1. Supported Mesh Formats & Built-in Models

The application can load external 3D geometry files:
* **Wavefront OBJ (`.obj`)**: Recommended for multi-part spacecraft assemblies with textures and material definitions.
* **Stereolithography (`.stl`)**: Binary or ASCII triangulated CAD geometry.
* **GL Transmission Format (`.gltf`, `.glb`)**: Modern compressed 3D transmission format.
* **Bundled CubeSat Model**: A high-fidelity 3U/6U CubeSat model featuring body panels, deployable solar wings, and camera apertures is bundled directly with the application.

### Loading a Model
* **Custom Model**: In the menu bar, choose **View -> Load 3D Spacecraft Model…** and select your CAD file.
* **Default Model**: Choose **View -> Use Bundled CubeSat Model** to revert to the default satellite geometry.

---

## 2. Model Alignment Offsets (YPR)

In many engineering workflows, CAD coordinate systems do not match the flight dynamics body frame:
* CAD designers may orient $+Z$ along the launch vehicle adapter, whereas flight dynamics defines $+Z$ along the instrument boresight.
* To eliminate the need for external mesh editing, the application includes a **Model Alignment** transform:
  $$\mathbf{R}_{\text{mesh\_to\_body}} = \mathbf{R}_x(\phi_{\text{align}}) \mathbf{R}_y(\theta_{\text{align}}) \mathbf{R}_z(\psi_{\text{align}})$$

To adjust alignment:
1. Open **View -> Model Alignment…**.
2. Enter the Yaw ($\psi$), Pitch ($\theta$), and Roll ($\phi$) offsets in degrees.
3. The 3D viewport updates immediately to reflect the corrected mesh orientation without modifying the underlying scientific kinematics.

---

## 3. Instrument Boresight Axis Definition

The primary optical or antenna payload is modeled as a unit direction vector $\mathbf{b}_{\text{body}} \in \mathbb{R}^3$ defined in the spacecraft body frame:

* **Configured Axis**: Set via **Mission Configuration -> Boresight Axis**. Options include:
  * $+Z$ (Default nadir-pointing optic for Earth Observation).
  * $+X$ (Velocity/ram-pointing instrument).
  * $+Y$ (Cross-track or solar tracker).
  * Arbitrary unit vector $[b_x, b_y, b_z]^T$.
* **3D Visualizer Representation**: Rendered as an illuminated cyan conical beam projecting from the spacecraft origin outward along $\mathbf{b}_{\text{body}}$.
* **Pointing Computation**: At any mission time $t$, the inertial boresight vector is computed via:
  $$\mathbf{b}_{\text{inertial}}(t) = \mathbf{R}_{\text{body\_to\_ref}}^T(t) \cdot \mathbf{b}_{\text{body}}$$

---

## 4. Visual Elements & Display Toggles

Under the **View** menu, users can independently toggle the following 3D visual helpers:
* **Body Axes ($X, Y, Z$)**: Red (+X, Roll), Green (+Y, Pitch), Blue (+Z, Yaw) triad anchored to the spacecraft center of mass.
* **Reference Axes**: Fixed inertial reference coordinate frame triad.
* **Boresight Beam**: Cyan cone showing the payload field-of-view vector.
* **Reaction Wheel Vectors**: Purple arrows displaying the spin axis $\mathbf{a}_i$ of each configured reaction wheel, with arrow length scaling proportional to wheel spin speed or motor torque.
* **Ground Grid**: Inertial reference plane grid providing visual orientation depth.

