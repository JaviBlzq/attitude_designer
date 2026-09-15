---
title: 21. Scientific & Mathematical Conventions
category: Mathematical Theory
tags: [conventions, euler angles, quaternions, so3, lie algebra, matrix log, body rates]
summary: Coordinate frame definitions, STK 3-2-1 Euler rotation sequence, quaternion convention, and SO(3) Lie algebra matrix logarithm formulation for physical body rates.
---

# 21. Scientific & Mathematical Conventions

Spacecraft flight dynamics requires strict, unambiguous definitions of reference frames, rotation sequences, and kinematic rate mappings. This chapter documents all mathematical conventions implemented in STK Attitude Designer.

---

## 1. Coordinate Frames

```mermaid
graph LR
    subgraph Inertial ["Reference Frame (R)"]
        XR["X_R: Inertial Benchmark"]
        YR["Y_R: Inertial Benchmark"]
        ZR["Z_R: Inertial Benchmark"]
    end

    subgraph Body ["Spacecraft Body Frame (B)"]
        XB["X_B: Roll Axis (Velocity / Flight Direction)"]
        YB["Y_B: Pitch Axis (Solar Array Deployment)"]
        ZB["Z_B: Yaw Axis (Payload Boresight / Nadir)"]
    end

    Inertial -->|Rotation Matrix R_b2r(t)| Body
```

* **Reference Frame ($\mathcal{F}_R$)**: Right-handed orthogonal frame (typically STK Satellite Orbit Coordinate Frame, Radial-Intrack-Crosstrack [RIC], or J2000 Celestial Reference).
* **Spacecraft Body Frame ($\mathcal{F}_B$)**: Right-handed orthogonal frame fixed to the satellite structure:
  * $+X_B$: Roll axis.
  * $+Y_B$: Pitch axis.
  * $+Z_B$: Yaw axis (default optical instrument boresight).

---

## 2. STK 3-2-1 Yaw-Pitch-Roll Sequence

Attitude orientation is parameterized by three consecutive elementary Euler angle rotations in the **3-2-1 sequence**:

$$\mathbf{R}_{\text{b2r}} = \mathbf{R}_x(\phi) \cdot \mathbf{R}_y(\theta) \cdot \mathbf{R}_z(\psi)$$

Where:
* $\psi$: **Yaw** angle (rotation about $+Z$).
* $\theta$: **Pitch** angle (rotation about $+Y$).
* $\phi$: **Roll** angle (rotation about $+X$).

### Elementary Rotation Matrices
$$\mathbf{R}_z(\psi) = \begin{bmatrix} \cos\psi & \sin\psi & 0 \\ -\sin\psi & \cos\psi & 0 \\ 0 & 0 & 1 \end{bmatrix}$$
$$\mathbf{R}_y(\theta) = \begin{bmatrix} \cos\theta & 0 & -\sin\theta \\ 0 & 1 & 0 \\ \sin\theta & 0 & \cos\theta \end{bmatrix}$$
$$\mathbf{R}_x(\phi) = \begin{bmatrix} 1 & 0 & 0 \\ 0 & \cos\phi & \sin\phi \\ 0 & -\sin\phi & \cos\phi \end{bmatrix}$$

---

## 3. Quaternion Ordering & Normalization

Quaternions are represented as 4-dimensional unit vectors:
$$\mathbf{q} = \begin{bmatrix} q_1 \\ q_2 \\ q_3 \\ q_4 \end{bmatrix} = \begin{bmatrix} \mathbf{e} \sin(\Phi/2) \\ \cos(\Phi/2) \end{bmatrix}$$

* $q_1, q_2, q_3$: Vector components along the Euler principal rotation axis $\mathbf{e}$.
* $q_4$: Scalar component corresponding to rotation angle $\Phi$.
* **STK Compliance**: This matches Ansys STK's `Format Quaternions` definition where $q_4$ is scalar and placed last.

---

## 4. Body Rates vs. Euler Rates ($SO(3)$ Lie Algebra)

A fundamental misconception in preliminary spacecraft design is equating Euler angle rates $(\dot{\phi}, \dot{\theta}, \dot{\psi})$ to physical spacecraft body rates $(p, q, r)$:

$$\begin{bmatrix} p \\ q \\ r \end{bmatrix} \ne \begin{bmatrix} \dot{\phi} \\ \dot{\theta} \\ \dot{\psi} \end{bmatrix}$$

When multiple axes rotate simultaneously, kinematic frame transport couples the components:
$$\begin{bmatrix} p \\ q \\ r \end{bmatrix} = \begin{bmatrix} 1 & 0 & -\sin\theta \\ 0 & \cos\phi & \sin\phi\cos\theta \\ 0 & -\sin\phi & \cos\phi\cos\theta \end{bmatrix} \begin{bmatrix} \dot{\phi} \\ \dot{\theta} \\ \dot{\psi} \end{bmatrix}$$

### Exact $SO(3)$ Matrix Logarithm Computation
To achieve machine-precision body rates without Euler singularity gimbal-lock issues ($|\theta| \to 90^\circ$), STK Attitude Designer extracts the angular velocity vector directly from the $SO(3)$ Lie group matrix logarithm between consecutive attitude rotation matrices:

Let $\Delta \mathbf{R} = \mathbf{R}(t_{k+1}) \mathbf{R}^T(t_k)$ be the relative rotation over interval $\Delta t = t_{k+1} - t_k$.
$$\boldsymbol{\omega}_{\times} = \frac{1}{\Delta t} \log(\Delta \mathbf{R}) \in \mathfrak{so}(3)$$
$$\boldsymbol{\omega}_{\times} = \begin{bmatrix} 0 & -r & q \\ r & 0 & -p \\ -q & p & 0 \end{bmatrix}$$
Where:
$$\theta_{\text{rot}} = \arccos\left( \frac{\operatorname{Tr}(\Delta \mathbf{R}) - 1}{2} \right)$$
$$\boldsymbol{\omega}_{\times} = \frac{\theta_{\text{rot}}}{2 \sin\theta_{\text{rot}} \Delta t} \left( \Delta \mathbf{R} - \Delta \mathbf{R}^T \right)$$
This yields physical body angular velocity vectors that are mathematically exact and free from coordinate singularities.

