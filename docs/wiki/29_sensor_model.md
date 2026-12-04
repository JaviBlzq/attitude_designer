---
title: Optical Sensor Model & Mounting Geometry
category: Mission Geometry
tags: [sensor, optics, fov, boresight, mounting, rectangular, conical, v4]
summary: Technical reference for optical sensor geometries, mounting transformations, and unit ray generation.
---

# Optical Sensor Model & Mounting Geometry

## 1. Sensor Optics & Coordinate Frames

The payload sensor model describes the geometry of Earth-observing optical instruments, radiometers, and star trackers.

- **Sensor Coordinate Frame ($\mathcal{F}_{\text{sensor}}$)**:
  - $\hat{\mathbf{Z}}_{\text{sensor}}$: Optical boresight / principal optical ray ($[0, 0, 1]^T$).
  - $\hat{\mathbf{X}}_{\text{sensor}}$: Along-track dimension under nominal identity mounting.
  - $\hat{\mathbf{Y}}_{\text{sensor}}$: Cross-track dimension under nominal identity mounting.

```mermaid
graph TD
    A[Sensor Frame: +Z Boresight] -->|R_mount: Euler 321| B[Satellite Body Frame]
    B -->|R_final: Program + FMC| C[VVLH Local Orbital Frame]
    C -->|R_vvlh_to_ecef| D[ECEF Geodetic Frame]
    D -->|Ray-Ellipsoid Intersect| E[WGS84 Ground Footprint]
```

---

## 2. Sensor Geometry Types

### 2.1 Rectangular FOV (Pushbroom & Framing Cameras)
Defined by two orthogonal angular extents:
- $\text{FOV}_x$: Along-track optical extent [deg] (half-angle $\theta_{\text{along}} = \text{FOV}_x / 2$).
- $\text{FOV}_y$: Cross-track optical extent [deg] (half-angle $\theta_{\text{cross}} = \text{FOV}_y / 2$).

In the sensor frame, the central boresight and 4 ordered boundary corner rays are:
$$\hat{\mathbf{u}}_0 = \begin{bmatrix} 0 \\ 0 \\ 1 \end{bmatrix}$$
$$\mathbf{v}_1 = \begin{bmatrix} +\tan\theta_{\text{along}} \\ +\tan\theta_{\text{cross}} \\ 1 \end{bmatrix}, \quad
\mathbf{v}_2 = \begin{bmatrix} -\tan\theta_{\text{along}} \\ +\tan\theta_{\text{cross}} \\ 1 \end{bmatrix}, \quad
\mathbf{v}_3 = \begin{bmatrix} -\tan\theta_{\text{along}} \\ -\tan\theta_{\text{cross}} \\ 1 \end{bmatrix}, \quad
\mathbf{v}_4 = \begin{bmatrix} +\tan\theta_{\text{along}} \\ -\tan\theta_{\text{cross}} \\ 1 \end{bmatrix}$$
$$\hat{\mathbf{u}}_i = \frac{\mathbf{v}_i}{\|\mathbf{v}_i\|}$$

### 2.2 Conical FOV (Circular Payloads & Radiometers)
Defined by full cone angle $\text{FOV}_{\text{cone}}$ (half-cone $\gamma = \text{FOV}_{\text{cone}} / 2$) and boundary discretization $N \ge 16$ (default $N = 32$):
$$\hat{\mathbf{u}}_k = \begin{bmatrix} \sin\gamma \cos\alpha_k \\ \sin\gamma \sin\alpha_k \\ \cos\gamma \end{bmatrix} \quad \text{where } \alpha_k = \frac{2\pi k}{N}, \quad k \in \{0, \dots, N-1\}$$

---

## 3. Mounting Transformation & Body Offsets

The sensor is rigidly fixed to the satellite structure via:
1. **Mounting Orientation Matrix ($\mathbf{R}_{\text{mount}}$)**:
   Defined by extrinsic 3-2-1 Euler angles (Yaw $\psi_m$, Pitch $\theta_m$, Roll $\phi_m$):
   $$\mathbf{R}_{\text{mount}} = \mathbf{R}_z(\psi_m) \mathbf{R}_y(\theta_m) \mathbf{R}_x(\phi_m)$$
2. **Mounting Translation Offset ($\mathbf{d}_{\text{mount}}$)**:
   Vector $[d_x, d_y, d_z]^T$ in meters expressing the entrance pupil displacement in satellite body coordinates.

### Transformed Ray in ECEF:
$$\hat{\mathbf{u}}_{\text{ECEF}}(t) = \mathbf{R}_{\text{VVLH}\to\text{ECEF}}(t) \, \mathbf{R}_{\text{body}\to\text{VVLH}}(t) \, \mathbf{R}_{\text{mount}} \, \hat{\mathbf{u}}_{\text{sensor}}$$
$$\mathbf{s}_{\text{sensor, ECEF}}(t) = \mathbf{s}_{\text{sat, ECEF}}(t) + \mathbf{R}_{\text{VVLH}\to\text{ECEF}}(t) \, \mathbf{R}_{\text{body}\to\text{VVLH}}(t) \, \mathbf{d}_{\text{mount}}$$
