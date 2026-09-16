# 05 — Reference Frames & Coordinate Transformations

## 1. Overview & Architectural Role

A rigorous definition of reference frames and transformations is fundamental to `STK Attitude Designer v4.0`. The application couples orbital propagation (inertial/quasi-inertial), Earth rotation and surface geometry (Earth-fixed), spacecraft attitude kinematics (local orbital and body-fixed), and payload optics (sensor-fixed).

This document establishes:
1. Exact mathematical definitions for all reference frames.
2. Coordinate basis vectors and handedness.
3. Transformation matrices and kinematic transport terms (velocities and angular rates).
4. Alignment with existing codebase conventions (`scipy.spatial.transform.Rotation`, Euler angle sequences, and VVLH definitions).
5. Numerical tolerances and validation benchmarks.

```
       [TEME] (True Equator, Mean Equinox - SGP4 output)
         │
         │ R_z(θ_GMST)
         ▼
       [ECEF] (Earth-Centered Earth-Fixed / WGS84)
         ▲
         │ Gram-Schmidt from r_sat(t), v_sat(t)
         ▼
       [VVLH] (Vehicle Velocity Local Horizontal / Nadir-pointing)
         │
         │ R_prog(t) * R_fmc(t)
         ▼
       [Body] (Spacecraft Principal / Structural Axes)
         │
         │ R_mount (Fixed Payload Installation)
         ▼
      [Sensor] (Payload Optical Frame: +Z = Boresight)
```

---

## 2. Mathematical Notation & Sign Conventions

### 2.1 Direction Cosine Matrices (DCM)
We adopt the **passive rotation** convention standard in aerospace engineering (Goldstein, Wertz):
$$\mathbf{v}_B = \mathbf{R}_{A \to B} \, \mathbf{v}_A$$
where:
- $\mathbf{v}_A$ is the column vector of components in frame $A$.
- $\mathbf{v}_B$ is the column vector of components in frame $B$.
- $\mathbf{R}_{A \to B} \in SO(3)$ is an orthogonal matrix: $\mathbf{R}_{A \to B}^{-1} = \mathbf{R}_{A \to B}^T = \mathbf{R}_{B \to A}$.
- Rows of $\mathbf{R}_{A \to B}$ are the unit basis vectors of frame $B$ expressed in frame $A$:
  $$\mathbf{R}_{A \to B} = \begin{bmatrix} \hat{\mathbf{x}}_B^T \\ \hat{\mathbf{y}}_B^T \\ \hat{\mathbf{z}}_B^T \end{bmatrix}_{\text{in } A}$$

### 2.2 Quaternions
Quaternions are represented as Hamilton quaternions $\mathbf{q} = [q_x, q_y, q_z, q_w]^T$ with scalar-last convention matching `scipy.spatial.transform.Rotation`:
$$\|\mathbf{q}\| = \sqrt{q_x^2 + q_y^2 + q_z^2 + q_w^2} = 1.0$$
The rotation operation on a vector $\mathbf{v}$ is:
$$\mathbf{v}' = \mathbf{q} \otimes [0, \mathbf{v}] \otimes \mathbf{q}^*$$

---

## 3. Reference Frame Definitions

### 3.1 TEME (True Equator, Mean Equinox)
- **Origin**: Center of mass of the Earth.
- **Fundamental Plane**: True equator of date.
- **Reference Direction ($\hat{\mathbf{X}}_{\text{TEME}}$)**: Mean equinox of date.
- **Z-Axis ($\hat{\mathbf{Z}}_{\text{TEME}}$)**: True Earth rotation axis (celestial ephemeris pole).
- **Y-Axis ($\hat{\mathbf{Y}}_{\text{TEME}}$)**: Completes right-handed system: $\hat{\mathbf{Y}} = \hat{\mathbf{Z}} \times \hat{\mathbf{X}}$.
- **Context**: Natural coordinate system of SGP4 analytical propagation from NORAD Two-Line Element sets (Vallado et al., 2006, AIAA 2006-6753).

### 3.2 ECEF (Earth-Centered, Earth-Fixed / WGS84)
- **Origin**: Center of mass of the Earth (WGS84 ellipsoid center).
- **Fundamental Plane**: Earth equatorial plane.
- **X-Axis ($\hat{\mathbf{X}}_{\text{ECEF}}$)**: Intersection of equatorial plane and IERS Reference Meridian (IRM / Greenwich zero meridian).
- **Z-Axis ($\hat{\mathbf{Z}}_{\text{ECEF}}$)**: IERS Reference Pole (IRP), co-linear with Earth rotation axis.
- **Y-Axis ($\hat{\mathbf{Y}}_{\text{ECEF}}$)**: Completes right-handed system ($90^\circ\text{E}$ meridian on equator).
- **Angular Velocity Vector**: $\boldsymbol{\omega}_\oplus = [0, 0, \omega_\oplus]^T$ with nominal $\omega_\oplus = 7.2921150 \times 10^{-5}\text{ rad/s}$.

### 3.3 VVLH (Vehicle Velocity Local Horizontal / Nadir-Pointing Frame)
The local orbital frame is the instantaneous reference frame defining the spacecraft's orbital trajectory and nominal Earth-pointing orientation.
- **Origin**: Spacecraft center of mass $\mathbf{r}_{\text{sat}}$.
- **Z-Axis ($\hat{\mathbf{Z}}_{\text{VVLH}}$)**: Nadir unit vector, directed from satellite center of mass toward the geocentric center of the Earth:
  $$\hat{\mathbf{Z}}_{\text{VVLH}} = -\frac{\mathbf{r}_{\text{sat}}}{\|\mathbf{r}_{\text{sat}}\|}$$
- **Y-Axis ($\hat{\mathbf{Y}}_{\text{VVLH}}$)**: Negative orbit normal, perpendicular to the instantaneous orbital plane:
  $$\hat{\mathbf{Y}}_{\text{VVLH}} = \frac{\mathbf{v}_{\text{sat}} \times \mathbf{r}_{\text{sat}}}{\|\mathbf{v}_{\text{sat}} \times \mathbf{r}_{\text{sat}}\|}$$
- **X-Axis ($\hat{\mathbf{X}}_{\text{VVLH}}$)**: Along-track horizontal direction, completing the right-handed orthogonal triad:
  $$\hat{\mathbf{X}}_{\text{VVLH}} = \hat{\mathbf{Y}}_{\text{VVLH}} \times \hat{\mathbf{Z}}_{\text{VVLH}}$$

#### Handedness and Physical Orientation Proof
1. $\hat{\mathbf{X}}_{\text{VVLH}} \cdot \hat{\mathbf{Z}}_{\text{VVLH}} = (\hat{\mathbf{Y}}_{\text{VVLH}} \times \hat{\mathbf{Z}}_{\text{VVLH}}) \cdot \hat{\mathbf{Z}}_{\text{VVLH}} = 0$.
2. $\hat{\mathbf{X}}_{\text{VVLH}} \times \hat{\mathbf{Y}}_{\text{VVLH}} = (\hat{\mathbf{Y}}_{\text{VVLH}} \times \hat{\mathbf{Z}}_{\text{VVLH}}) \times \hat{\mathbf{Y}}_{\text{VVLH}} = \hat{\mathbf{Z}}_{\text{VVLH}} (\hat{\mathbf{Y}} \cdot \hat{\mathbf{Y}}) - \hat{\mathbf{Y}} (\hat{\mathbf{Z}} \cdot \hat{\mathbf{Y}}) = \hat{\mathbf{Z}}_{\text{VVLH}}$.
3. In a circular orbit ($\mathbf{r} \perp \mathbf{v}$), $\hat{\mathbf{X}}_{\text{VVLH}} = \frac{\mathbf{v}}{\|\mathbf{v}\|}$, pointing exactly in the instantaneous direction of flight.
4. When attitude offsets are zero, the spacecraft Body Frame is aligned with VVLH:
   - Body $+Z$ points Nadir (optical instruments observe Earth).
   - Body $+X$ points Along-Track (flight direction).
   - Body $+Y$ points Cross-Track (right of flight direction).

### 3.4 Spacecraft Body Frame ($\mathcal{F}_{\text{body}}$)
- **Origin**: Spacecraft structural reference point (center of mass).
- **X-Axis ($\hat{\mathbf{X}}_{\text{body}}$)**: Nominal velocity / along-track axis. Roll axis ($\phi$).
- **Y-Axis ($\hat{\mathbf{Y}}_{\text{body}}$)**: Nominal cross-track axis (starboard). Pitch axis ($\theta$).
- **Z-Axis ($\hat{\mathbf{Z}}_{\text{body}}$)**: Nominal boresight axis (nadir). Yaw axis ($\psi$).
- **Relation to existing v1–v3 profiles**:
  - In existing profiles, Roll scans sweep perpendicular to flight track ($\pm 6^\circ$ cross-track pendulum).
  - Pitch changes tilt along-track (forward/aft motion compensation).
  - Yaw changes rotate around the line of sight (ground track alignment or sun-angle trim).

### 3.5 Sensor Optical Frame ($\mathcal{F}_{\text{sensor}}$)
- **Origin**: Entrance pupil or optical nodal point of payload.
- **Z-Axis ($\hat{\mathbf{Z}}_{\text{sensor}}$)**: Optical boresight / principal optical ray ($\hat{\mathbf{u}}_{\text{boresight}} = [0, 0, 1]^T$).
- **X-Axis ($\hat{\mathbf{X}}_{\text{sensor}}$)**: Detector across-track or line-scan dimension.
- **Y-Axis ($\hat{\mathbf{Y}}_{\text{sensor}}$)**: Detector along-track dimension.
- **Mounting Matrix $\mathbf{R}_{\text{sensor}\to\text{body}}$**:
  Standard installation has $\mathbf{R}_{\text{sensor}\to\text{body}} = \mathbf{I}_{3\times 3}$.
  Non-zero installation angles (e.g. tilted pushbroom or star-tracker) are supported via Euler angles $(\alpha_x, \alpha_y, \alpha_z)$ or mounting quaternion $\mathbf{q}_{\text{mount}}$.

---

## 4. Frame Transformations & Kinematic Formulations

### 4.1 TEME to ECEF Transformation
The transformation from TEME to ECEF is dominated by Earth rotation around the Z-axis by the Greenwich Mean Sidereal Time (GMST):
$$\mathbf{R}_{\text{TEME} \to \text{ECEF}}(t) = \mathbf{R}_z(\theta_{\text{GMST}}(t)) = \begin{bmatrix} \cos\theta_{\text{GMST}} & \sin\theta_{\text{GMST}} & 0 \\ -\sin\theta_{\text{GMST}} & \cos\theta_{\text{GMST}} & 0 \\ 0 & 0 & 1 \end{bmatrix}$$

#### Calculation of GMST (AIA/IAU 1982 formulation matching Vallado):
Let $T_0$ be Julian centuries from J2000.0 ($JD_0 = 2451545.0$):
$$T_0 = \frac{JD - 2451545.0}{36525.0}$$
$$\theta_{\text{GMST-sec}} = 24110.54841 + 8640184.812866 \, T_0 + 0.093104 \, T_0^2 - 6.2 \times 10^{-6} \, T_0^3$$
$$\theta_{\text{GMST}}(t) = \left(\frac{\theta_{\text{GMST-sec}} \pmod{86400}}{86400} \times 2\pi\right) \text{ rad}$$

#### Position Transformation:
$$\mathbf{r}_{\text{ECEF}}(t) = \mathbf{R}_{\text{TEME} \to \text{ECEF}}(t) \, \mathbf{r}_{\text{TEME}}(t)$$

#### Velocity Transformation (Transport Velocity):
Differentiating with respect to time in the rotating Earth frame:
$$\mathbf{v}_{\text{ECEF}}(t) = \mathbf{R}_{\text{TEME} \to \text{ECEF}}(t) \, \mathbf{v}_{\text{TEME}}(t) - \boldsymbol{\omega}_\oplus \times \mathbf{r}_{\text{ECEF}}(t)$$
where $\boldsymbol{\omega}_\oplus = [0, 0, 7.2921150 \times 10^{-5}]^T\text{ rad/s}$.

### 4.2 ECEF to VVLH Transformation
Given the instantaneous spacecraft state in ECEF $(\mathbf{r}_{\text{ECEF}}, \mathbf{v}_{\text{ECEF}})$:
1. Compute $\hat{\mathbf{z}}_{\text{vvlh}} = -\frac{\mathbf{r}_{\text{ECEF}}}{\|\mathbf{r}_{\text{ECEF}}\|}$.
2. Compute $\mathbf{h} = \mathbf{v}_{\text{ECEF}} \times \mathbf{r}_{\text{ECEF}}$.
3. Compute $\hat{\mathbf{y}}_{\text{vvlh}} = \frac{\mathbf{h}}{\|\mathbf{h}\|}$.
4. Compute $\hat{\mathbf{x}}_{\text{vvlh}} = \hat{\mathbf{y}}_{\text{vvlh}} \times \hat{\mathbf{z}}_{\text{vvlh}}$.
5. The rotation matrix expressing ECEF vectors in VVLH is:
   $$\mathbf{R}_{\text{ECEF} \to \text{VVLH}} = \begin{bmatrix} \hat{\mathbf{x}}_{\text{vvlh}}^T \\ \hat{\mathbf{y}}_{\text{vvlh}}^T \\ \hat{\mathbf{z}}_{\text{vvlh}}^T \end{bmatrix}$$
6. The inverse transformation (VVLH to ECEF) is:
   $$\mathbf{R}_{\text{VVLH} \to \text{ECEF}} = \mathbf{R}_{\text{ECEF} \to \text{VVLH}}^T = \begin{bmatrix} \hat{\mathbf{x}}_{\text{vvlh}} & \hat{\mathbf{y}}_{\text{vvlh}} & \hat{\mathbf{z}}_{\text{vvlh}} \end{bmatrix}$$

### 4.3 VVLH to Body Transformation
The total attitude rotation from VVLH to the spacecraft Body frame is composed of:
1. Nominal programmed attitude $\mathbf{R}_{\text{prog}}(t)$ (from Hold, Slew, Scan timeline).
2. FMC correction rotation $\mathbf{R}_{\text{fmc}}(t)$ (when active).

$$\mathbf{R}_{\text{VVLH} \to \text{body}}(t) = \mathbf{R}_{\text{fmc}}(t) \, \mathbf{R}_{\text{prog}}(t)$$
*(Note: When FMC is Off, $\mathbf{R}_{\text{fmc}} = \mathbf{I}_{3\times 3}$.)*

The body to VVLH rotation is:
$$\mathbf{R}_{\text{body} \to \text{VVLH}}(t) = \mathbf{R}_{\text{VVLH} \to \text{body}}^T(t)$$

### 4.4 Body to Sensor Transformation
For a sensor rigidly mounted at orientation $\mathbf{R}_{\text{mount}}$:
$$\mathbf{R}_{\text{sensor} \to \text{body}} = \mathbf{R}_{\text{mount}}$$
$$\mathbf{R}_{\text{sensor} \to \text{ECEF}}(t) = \mathbf{R}_{\text{VVLH} \to \text{ECEF}}(t) \, \mathbf{R}_{\text{body} \to \text{VVLH}}(t) \, \mathbf{R}_{\text{sensor} \to \text{body}}$$

### 4.5 Ray Direction in ECEF
For any ray defined by unit vector $\hat{\mathbf{u}}_{\text{sensor}}$ in the sensor frame (e.g. boresight $[0, 0, 1]^T$ or corner rays):
$$\hat{\mathbf{u}}_{\text{ECEF}}(t) = \mathbf{R}_{\text{sensor} \to \text{ECEF}}(t) \, \hat{\mathbf{u}}_{\text{sensor}}$$

---

## 5. Angular Velocity Composition

The total inertial angular velocity $\boldsymbol{\omega}_{\text{inertial}}$ in body coordinates is required for ADCS torque computation:
$$\boldsymbol{\omega}_{\text{body}} = \boldsymbol{\omega}_{\text{body/vvlh}} + \mathbf{R}_{\text{VVLH} \to \text{body}} \, \boldsymbol{\omega}_{\text{vvlh/inertial}}$$
where:
- $\boldsymbol{\omega}_{\text{vvlh/inertial}} \approx \begin{bmatrix} 0 \\ -\omega_{\text{orbit}} \\ 0 \end{bmatrix}_{\text{VVLH}}$ with mean orbital rate $\omega_{\text{orbit}} = \sqrt{\frac{\mu}{a^3}}$.
- For typical LEO at 561 km ($r \approx 6939\text{ km}$), $\omega_{\text{orbit}} \approx 0.00109\text{ rad/s} \approx 0.0625^\circ/\text{s}$.
- $\boldsymbol{\omega}_{\text{body/vvlh}}$ is the commanded body rate derived from the programmed profile plus FMC rate.

---

## 6. Software Architecture & Python Interfaces

```python
# src/attitude_designer/geometry/frames.py
from dataclasses import dataclass
import numpy as np
from scipy.spatial.transform import Rotation

@dataclass(frozen=True)
class VVLHFrame:
    x_axis: np.ndarray  # Shape (3,), Along-track unit vector in ECEF
    y_axis: np.ndarray  # Shape (3,), Cross-track unit vector in ECEF
    z_axis: np.ndarray  # Shape (3,), Nadir unit vector in ECEF

    @property
    def r_ecef_to_vvlh(self) -> np.ndarray:
        """3x3 rotation matrix transforming vectors from ECEF to VVLH."""
        return np.vstack([self.x_axis, self.y_axis, self.z_axis])

    @property
    def r_vvlh_to_ecef(self) -> np.ndarray:
        """3x3 rotation matrix transforming vectors from VVLH to ECEF."""
        return self.r_ecef_to_vvlh.T

def compute_gmst_rad(jd: float) -> float:
    """Compute Greenwich Mean Sidereal Time in radians for given Julian Date."""
    t0 = (jd - 2451545.0) / 36525.0
    sec = 24110.54841 + 8640184.812866 * t0 + 0.093104 * (t0**2) - 6.2e-6 * (t0**3)
    return float((sec % 86400.0) / 86400.0 * (2.0 * np.pi))

def teme_to_ecef(r_teme: np.ndarray, v_teme: np.ndarray, jd: float) -> tuple[np.ndarray, np.ndarray]:
    """Transform state vector from TEME to ECEF frame."""
    theta = compute_gmst_rad(jd)
    c, s = np.cos(theta), np.sin(theta)
    r_z = np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    
    r_ecef = r_z @ r_teme
    omega_earth = np.array([0.0, 0.0, 7.2921150e-5], dtype=np.float64)
    v_ecef = (r_z @ v_teme) - np.cross(omega_earth, r_ecef)
    return r_ecef, v_ecef

def construct_vvlh_frame(r_ecef: np.ndarray, v_ecef: np.ndarray) -> VVLHFrame:
    """Construct orthogonal VVLH unit axes in ECEF coordinates."""
    r_norm = np.linalg.norm(r_ecef)
    if r_norm < 1e-6:
        raise ValueError("Position vector near zero; cannot define VVLH frame.")
    
    z_axis = -r_ecef / r_norm
    h = np.cross(v_ecef, r_ecef)
    h_norm = np.linalg.norm(h)
    if h_norm < 1e-6:
        raise ValueError("Velocity parallel to position; orbital angular momentum is zero.")
    
    y_axis = h / h_norm
    x_axis = np.cross(y_axis, z_axis)
    x_axis /= np.linalg.norm(x_axis)
    
    return VVLHFrame(x_axis=x_axis, y_axis=y_axis, z_axis=z_axis)
```

---

## 7. Numerical Verification Benchmarks

| Test Case | Input Conditions | Expected Behavior | Tolerance |
|:---|:---|:---|:---|
| **VVLH Orthogonality** | Arbitrary elliptical LEO state $(\mathbf{r}, \mathbf{v})$ | $\mathbf{R} \mathbf{R}^T = \mathbf{I}$, $\det(\mathbf{R}) = 1.0$ | $|\det(\mathbf{R}) - 1| < 10^{-14}$ |
| **Circular Orbit VVLH** | Equatorial circular orbit $\mathbf{r} = [R, 0, 0]^T$, $\mathbf{v} = [0, V, 0]^T$ | $\hat{\mathbf{z}} = [-1, 0, 0]^T$, $\hat{\mathbf{x}} = [0, 1, 0]^T$, $\hat{\mathbf{y}} = [0, 0, -1]^T$ | $< 10^{-12}$ |
| **Polar Orbit VVLH** | Polar orbit $\mathbf{r} = [0, 0, R]^T$, $\mathbf{v} = [-V, 0, 0]^T$ | $\hat{\mathbf{z}} = [0, 0, -1]^T$, $\hat{\mathbf{x}} = [-1, 0, 0]^T$, $\hat{\mathbf{y}} = [0, -1, 0]^T$ | $< 10^{-12}$ |
| **TEME $\to$ ECEF Velocity** | Geostationary position $\mathbf{r}_{\text{GEO}} = [42164\text{ km}, 0, 0]^T$ | $\mathbf{v}_{\text{ECEF}} = [0, 0, 0]^T$ | $< 1\text{ mm/s}$ |
| **Boresight Ray at Nadir** | Zero attitude offset $(\phi, \theta, \psi) = (0, 0, 0)$ | Sensor boresight ray in ECEF points exactly $-\mathbf{r}_{\text{sat}} / \|\mathbf{r}_{\text{sat}}\|$ | Angular error $< 10^{-12}\text{ rad}$ |

