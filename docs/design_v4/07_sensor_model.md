# 07 — Sensor Optics, FOV & Ground Footprint Model

## 1. Overview & Objective

The sensor model in `STK Attitude Designer v4.0` defines the optical payload geometry, field of view (FOV), and projection onto the WGS84 Earth surface. It provides:
1. Support for both **Rectangular FOV** (pushbroom, framing cameras) and **Conical FOV** (circular optics, radiometers, star trackers).
2. Rigid sensor mounting transformations relative to the satellite body frame.
3. Closed-form generation of boundary rays (corners / perimeter) and boresight ray.
4. Projection of rays onto WGS84 to produce instantaneous ground footprint polygons.
5. Calculation of swath width, along-track footprint length, ground incidence, and surface area.
6. Temporal swath accumulation across the simulation timeline.
7. Handling of horizon-clipping and Earth-limb escape.

---

## 2. Sensor Optical Geometries

```
          +X_sensor (Across-Track)
              ▲
              │   Corner 2 (-θx, +θy)      Corner 1 (+θx, +θy)
              │       ┌──────────────────────┐
              │       │                      │
              │       │          +           │
              │       │      Boresight       │
              │       │       (0, 0)         │
              │       │                      │
              │       └──────────────────────┘
              │   Corner 3 (-θx, -θy)      Corner 4 (+θx, -θy)
              └────────────────────────────────────────► +Y_sensor (Along-Track)
                           +Z_sensor (Points into page / Nadir)
```

### 2.1 Rectangular FOV
Defined by two angular extents:
- Full across-track angle $\text{FOV}_x$ (or half-angle $\theta_x = \text{FOV}_x / 2$).
- Full along-track angle $\text{FOV}_y$ (or half-angle $\theta_y = \text{FOV}_y / 2$).

In the sensor coordinate frame ($\hat{\mathbf{Z}}_{\text{sensor}}$ = optical axis = $[0, 0, 1]^T$):
- **Boresight Ray**:
  $$\hat{\mathbf{u}}_{\text{sensor}, 0} = \begin{bmatrix} 0 \\ 0 \\ 1 \end{bmatrix}$$
- **Four Corner Rays**:
  For $i \in \{1, 2, 3, 4\}$ with signs $(s_{x,i}, s_{y,i}) \in \{(+1, +1), (-1, +1), (-1, -1), (+1, -1)\}$:
  $$\mathbf{v}_{\text{corner}, i} = \begin{bmatrix} s_{x,i} \tan\theta_x \\ s_{y,i} \tan\theta_y \\ 1.0 \end{bmatrix}, \quad \hat{\mathbf{u}}_{\text{sensor}, i} = \frac{\mathbf{v}_{\text{corner}, i}}{\|\mathbf{v}_{\text{corner}, i}\|}$$

### 2.2 Conical FOV
Defined by a full cone angle $\text{FOV}_{\text{cone}}$ (or half-cone angle $\gamma = \text{FOV}_{\text{cone}} / 2$).
- **Boresight Ray**: $\hat{\mathbf{u}}_{\text{sensor}, 0} = [0, 0, 1]^T$.
- **Perimeter Rays**: Discretized into $N$ boundary rays ($N \ge 16$, default $N = 32$ for smooth polygon rendering):
  $$\hat{\mathbf{u}}_{\text{sensor}, k} = \begin{bmatrix} \sin\gamma \cos\alpha_k \\ \sin\gamma \sin\alpha_k \\ \cos\gamma \end{bmatrix}, \quad \alpha_k = \frac{2\pi k}{N}, \quad k \in \{0, 1, \dots, N-1\}$$

---

## 3. Sensor Mounting Transformation

The payload is rigidly mounted to the satellite structural body frame:
- **Mounting Rotation**: Defined by Euler angles $(\alpha_{\text{roll}}, \alpha_{\text{pitch}}, \alpha_{\text{yaw}})$ or quaternion $\mathbf{q}_{\text{mount}}$.
  $$\mathbf{R}_{\text{mount}} = \mathbf{R}_{\text{sensor} \to \text{body}}$$
  *(Default is identity matrix $\mathbf{I}_{3\times 3}$, meaning $+Z_{\text{sensor}}$ points along $+Z_{\text{body}}$, which points Nadir when attitude is zero).*
- **Mounting Offset Translation**:
  $\mathbf{d}_{\text{mount}} = [d_x, d_y, d_z]^T$ in meters within the body frame.
  *(Default is $[0, 0, 0]^T$; at orbital altitudes $>500\text{ km}$, a $1\text{ m}$ body offset causes $< 2\text{ mm}$ ground variance, but is modeled for millimeter fidelity).*

### Ray Transformation to ECEF
For each unit ray $\hat{\mathbf{u}}_{\text{sensor}}$:
$$\hat{\mathbf{u}}_{\text{body}} = \mathbf{R}_{\text{mount}} \, \hat{\mathbf{u}}_{\text{sensor}}$$
$$\hat{\mathbf{u}}_{\text{vvlh}} = \mathbf{R}_{\text{body} \to \text{vvlh}}(t) \, \hat{\mathbf{u}}_{\text{body}} = \left( \mathbf{R}_{\text{fmc}}(t) \, \mathbf{R}_{\text{prog}}(t) \right)^T \hat{\mathbf{u}}_{\text{body}}$$
$$\hat{\mathbf{u}}_{\text{ECEF}}(t) = \mathbf{R}_{\text{vvlh} \to \text{ECEF}}(t) \, \hat{\mathbf{u}}_{\text{vvlh}}$$

Sensor origin position in ECEF:
$$\mathbf{s}_{\text{sensor, ECEF}}(t) = \mathbf{s}_{\text{sat, ECEF}}(t) + \mathbf{R}_{\text{vvlh} \to \text{ECEF}}(t) \, \mathbf{R}_{\text{body} \to \text{vvlh}}(t) \, \mathbf{d}_{\text{mount}}$$

---

## 4. Ground Footprint Polygon Generation

For each time step $t_k$:
1. Transform the boresight ray $\hat{\mathbf{u}}_{\text{sensor}, 0}$ and boundary rays $\hat{\mathbf{u}}_{\text{sensor}, i}$ to ECEF.
2. Intersect each ray with the WGS84 ellipsoid using `intersect_ray_wgs84()` (from Doc 06).
3. Record geodetic coordinates $(\phi_i, \lambda_i)$ and Cartesian intercepts $\mathbf{p}_i$.

### 4.1 Regimes of Earth Intersection
- **Fully Ground-Intercepted**:
  All boundary rays intersect the ellipsoid ($\Delta_i > 0, B_i < 0$).
  The footprint forms a valid closed polygon with $M$ vertices ($M = 4$ for rectangular, $M = N$ for conical).
- **Partially Clipped / Horizon Grazing**:
  One or more rays miss Earth ($\Delta_i < 0$ or $B_i \ge 0$).
  The sensor looks over the Earth limb into deep space.
  - The solver marks the footprint status as `PARTIAL_HORIZON_CLIPPED`.
  - Only intersecting rays are retained, with the limb boundary interpolated if visual display requires.
- **Complete Miss**:
  All rays miss Earth (e.g. extreme pitch/roll pointing into space).
  Footprint status is `OFF_EARTH`; ground footprint is empty.

---

## 5. Instantaneous Swath Width & Metrics

### 5.1 Across-Track Swath Width
For a rectangular FOV pointing near Nadir:
- Ground intercepts of left edge: midpoint of corner 2 and corner 3.
- Ground intercepts of right edge: midpoint of corner 1 and corner 4.
- Geodesic ground distance $W_{\text{cross}}$ is computed using the Great-Circle / ellipsoidal arc length:
  $$W_{\text{cross}} = a \cdot \sigma_{LR}$$
  where $\sigma_{LR}$ is the central angle between left and right points.

For flat-Earth / nadir approximation at altitude $h$:
$$W_{\text{cross, approx}} \approx 2 h \tan\theta_x$$
At $h = 561\text{ km}$ and $\text{FOV}_x = 1.5^\circ$ ($\theta_x = 0.75^\circ$):
$$W_{\text{cross}} \approx 2 \times 561 \times \tan(0.75^\circ) \approx 14.69\text{ km}$$

### 5.2 Along-Track Footprint Length
Similarly, the distance between forward edge and aft edge:
$$L_{\text{along, approx}} \approx 2 h \tan\theta_y$$
For $\text{FOV}_y = 0.5^\circ$ ($\theta_y = 0.25^\circ$):
$$L_{\text{along}} \approx 2 \times 561 \times \tan(0.25^\circ) \approx 4.90\text{ km}$$

### 5.3 Ground Speed of Footprint Boresight
Let $\mathbf{p}_{\text{ground}}(t)$ be the boresight ground intercept in ECEF.
The instantaneous footprint ground speed is:
$$v_{\text{ground}}(t) = \left\| \frac{d\mathbf{p}_{\text{ground}}(t)}{dt} \right\|$$
In the discrete timeline with step $\Delta t$:
$$v_{\text{ground}}(t_k) \approx \frac{\|\mathbf{p}_{\text{ground}}(t_{k+1}) - \mathbf{p}_{\text{ground}}(t_k)\|}{\Delta t}$$

*This metric is central to validating Forward Motion Compensation (FMC):*
- Nominal nadir ground track speed: $v_{\text{ground, nom}} \approx 7.0\text{ km/s}$.
- Under FMC Slowdown $s = 0.70$: $v_{\text{ground, fmc}} \approx (1 - 0.70) \times 7.0 \approx 2.1\text{ km/s}$.
- Under FMC Ground Lock $s = 1.0$: $v_{\text{ground, lock}} \approx 0.0\text{ m/s}$ (relative to rotating Earth surface).

---

## 6. Built-In Payload Presets

The application provides quick-selection presets for typical spaceborne optical missions:

| Preset Name | Geometry | Across-Track FOV | Along-Track FOV | Notes / Typical Mission |
|:---|:---|:---|:---|:---|
| **High-Resolution Pushbroom** | Rectangular | $1.5^\circ$ | $0.1^\circ$ | WorldView / Pleiades sub-meter imaging |
| **Wide-Swath Multispectral** | Rectangular | $15.0^\circ$ | $0.5^\circ$ | Sentinel-2 / Landsat-8 ($290\text{ km}$ swath) |
| **Medium Framing Camera** | Rectangular | $6.0^\circ$ | $4.5^\circ$ | Planetary / Lunar exploration framing camera |
| **Square Area Sensor** | Rectangular | $5.0^\circ$ | $5.0^\circ$ | Generic CubeSat Earth observation |
| **Circular Horizon Scanner** | Conical | Half-cone $15.0^\circ$ | - | Earth horizon / radiometer scanner |
| **Narrow Star Tracker** | Conical | Half-cone $8.0^\circ$ | - | Boresight star-tracker verification |

---

## 7. Data Structures & Python Interfaces

```python
# src/attitude_designer/sensor/model.py
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional
import numpy as np

class SensorGeometryType(str, Enum):
    RECTANGULAR = "rectangular"
    CONICAL = "conical"

@dataclass
class SensorDefinition:
    name: str = "Primary Optical Payload"
    geometry_type: SensorGeometryType = SensorGeometryType.RECTANGULAR
    
    # Rectangular FOV (degrees)
    fov_cross_track_deg: float = 1.5   # Total FOV across-track (FOV_x)
    fov_along_track_deg: float = 0.5   # Total FOV along-track (FOV_y)
    
    # Conical FOV (degrees)
    fov_cone_half_angle_deg: float = 5.0  # Cone half-angle (gamma)
    conical_resolution: int = 32          # Number of boundary points
    
    # Mounting orientation relative to satellite body (Euler roll, pitch, yaw in deg)
    mount_roll_deg: float = 0.0
    mount_pitch_deg: float = 0.0
    mount_yaw_deg: float = 0.0
    
    # Mounting offset in satellite body frame (meters)
    mount_offset_m: tuple[float, float, float] = (0.0, 0.0, 0.0)

    def generate_sensor_rays(self) -> tuple[np.ndarray, np.ndarray]:
        """Generate boresight and boundary unit rays in Sensor optical frame.
        
        Returns
        -------
        boresight : np.ndarray, shape (3,)
            Unit boresight ray [0, 0, 1]
        boundary_rays : np.ndarray, shape (M, 3)
            Unit boundary rays (4 for rectangular, N for conical)
        """
        boresight = np.array([0.0, 0.0, 1.0], dtype=np.float64)
        
        if self.geometry_type == SensorGeometryType.RECTANGULAR:
            tx = np.tan(np.radians(self.fov_cross_track_deg / 2.0))
            ty = np.tan(np.radians(self.fov_along_track_deg / 2.0))
            
            # 4 Corners: TR, TL, BL, BR
            corners = np.array([
                [tx, ty, 1.0],
                [-tx, ty, 1.0],
                [-tx, -ty, 1.0],
                [tx, -ty, 1.0],
            ], dtype=np.float64)
            norms = np.linalg.norm(corners, axis=1, keepdims=True)
            boundary_rays = corners / norms
            return boresight, boundary_rays
            
        elif self.geometry_type == SensorGeometryType.CONICAL:
            gamma = np.radians(self.fov_cone_half_angle_deg)
            alphas = np.linspace(0.0, 2.0 * np.pi, self.conical_resolution, endpoint=False)
            
            boundary_rays = np.column_stack([
                np.sin(gamma) * np.cos(alphas),
                np.sin(gamma) * np.sin(alphas),
                np.full_like(alphas, np.cos(gamma)),
            ])
            return boresight, boundary_rays
        else:
            raise ValueError(f"Unknown sensor geometry: {self.geometry_type}")

@dataclass
class InstantaneousFootprint:
    time_s: float
    boresight_ecef: Optional[np.ndarray]     # Shape (3,), meters
    boresight_lat_deg: Optional[float]
    boresight_lon_deg: Optional[float]
    boundary_ecef: list[np.ndarray]          # List of points on WGS84
    boundary_lat_lon: list[tuple[float, float]] # List of (lat, lon) in degrees
    is_fully_on_earth: bool
    swath_width_km: float
    along_track_length_km: float
    ground_speed_km_s: float
```

---

## 8. Verification Benchmarks

| Test Scenario | Geometry | Satellite State | Expected Output | Tolerance |
|:---|:---|:---|:---|:---|
| **Rectangular FOV Ray Norm** | $1.5^\circ \times 0.5^\circ$ | - | $\|\hat{\mathbf{u}}_i\| = 1.0$ for all 4 corners | $< 10^{-14}$ |
| **Conical FOV Symmetry** | $\gamma = 10.0^\circ, N=32$ | - | $\hat{\mathbf{u}}_k \cdot [0, 0, 1] = \cos(10^\circ)$ for all $k$ | $< 10^{-14}$ |
| **Nadir Swath Width** | $1.5^\circ \times 0.5^\circ$ | $561\text{ km}$ Nadir circular | $W_{\text{cross}} \approx 14.69\text{ km}$, $L_{\text{along}} \approx 4.90\text{ km}$ | $< 0.1\text{ km}$ |
| **Roll Offset Displacement** | $1.5^\circ \times 0.5^\circ$ with $+6^\circ$ Roll | $561\text{ km}$ circular | Footprint center shifted cross-track by $\approx 561 \tan(6^\circ) \approx 58.96\text{ km}$ | $< 0.5\text{ km}$ |
| **Off-Earth Pointing Detection** | Conical $\gamma=5^\circ$, Pitch $=85^\circ$ | $561\text{ km}$ circular | Discriminant $\Delta < 0$, `is_fully_on_earth = False`, boundary empty | Boolean exact |

