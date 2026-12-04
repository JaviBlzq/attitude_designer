# 06 — WGS84 Ellipsoid & Ground Geometry

## 1. Overview & Objective

The earth geometry engine of `STK Attitude Designer v4.0` replaces spherical approximations with the full WGS84 oblate ellipsoid model. This engine provides:
1. Closed-form, analytical quadratic ray-ellipsoid intersection for sensor boresight and field-of-view (FOV) corner rays.
2. High-precision, zero-external-dependency geodetic coordinate transformations (ECEF $\leftrightarrow$ Geodetic Latitude, Longitude, Altitude via Bowring's method).
3. Exact sub-satellite point (SSP) tracking and ground track generation.
4. Optical slant range, off-nadir angle, surface normal, and local incidence/elevation angles.
5. Detection and graceful handling of horizon graze, limb crossing, and deep space rays.

---

## 2. WGS84 Ellipsoidal Constants

Per NGA Standard NGA.STND.0036_1.0.0_WGS84:

| Parameter | Symbol | Definition / Exact Value | Unit |
|:---|:---|:---|:---|
| **Semi-major axis (Equatorial)** | $a$ | $6378137.0$ | $\text{m}$ |
| **Reciprocal of flattening** | $1/f$ | $298.257223563$ | - |
| **Flattening** | $f$ | $1 - b/a \approx 3.352810664747 \times 10^{-3}$ | - |
| **Semi-minor axis (Polar)** | $b$ | $a(1 - f) = 6356752.314245179$ | $\text{m}$ |
| **First eccentricity squared** | $e^2$ | $2f - f^2 = \frac{a^2 - b^2}{a^2} \approx 6.69437999014 \times 10^{-3}$ | - |
| **Second eccentricity squared** | $e'^2$ | $\frac{a^2 - b^2}{b^2} \approx 6.73949674228 \times 10^{-3}$ | - |
| **Nominal Earth rotation rate** | $\omega_\oplus$ | $7.2921150 \times 10^{-5}$ | $\text{rad/s}$ |
| **Standard Gravitational Parameter** | $\mu_\oplus$ | $3.986004418 \times 10^{14}$ | $\text{m}^3/\text{s}^2$ |

The implicit equation of the WGS84 surface in ECEF Cartesian coordinates $(x, y, z)$ is:
$$\frac{x^2 + y^2}{a^2} + \frac{z^2}{b^2} = 1$$

---

## 3. Closed-Form Ray-Ellipsoid Intersection

### 3.1 Problem Formulation
Let:
- Spacecraft position in ECEF be $\mathbf{s} = [s_x, s_y, s_z]^T$ (with $\|\mathbf{s}\| > a$).
- Line-of-sight unit vector in ECEF be $\hat{\mathbf{u}} = [u_x, u_y, u_z]^T$ with $\|\hat{\mathbf{u}}\| = 1$.
- Distance parameter along ray be $d > 0$.

Any point along the optical ray is given by:
$$\mathbf{r}(d) = \mathbf{s} + d \, \hat{\mathbf{u}} = \begin{bmatrix} s_x + d u_x \\ s_y + d u_y \\ s_z + d u_z \end{bmatrix}$$

### 3.2 Quadratic Derivation
Substituting the ray coordinates into the WGS84 ellipsoid surface equation:
$$\frac{(s_x + d u_x)^2 + (s_y + d u_y)^2}{a^2} + \frac{(s_z + d u_z)^2}{b^2} = 1$$

Expanding powers of $d$:
$$d^2 \left( \frac{u_x^2 + u_y^2}{a^2} + \frac{u_z^2}{b^2} \right) + 2d \left( \frac{s_x u_x + s_y u_y}{a^2} + \frac{s_z u_z}{b^2} \right) + \left( \frac{s_x^2 + s_y^2}{a^2} + \frac{s_z^2}{b^2} - 1 \right) = 0$$

This yields the canonical quadratic equation:
$$A d^2 + B d + C = 0$$
where:
$$A = \frac{u_x^2 + u_y^2}{a^2} + \frac{u_z^2}{b^2}$$
$$B = 2 \left( \frac{s_x u_x + s_y u_y}{a^2} + \frac{s_z u_z}{b^2} \right)$$
$$C = \frac{s_x^2 + s_y^2}{a^2} + \frac{s_z^2}{b^2} - 1$$

### 3.3 Root Analysis & Intersection Criteria
Because the satellite is in orbit above the Earth surface:
$$C > 0 \quad (\text{since } \|\mathbf{s}\| > a > b)$$
Because $\hat{\mathbf{u}}$ is a real unit vector:
$$A > 0$$

The discriminant is:
$$\Delta = B^2 - 4AC$$

We have three physical regimes:
1. **$\Delta < 0$ (Miss / Space)**: The ray does not intersect the ellipsoid. The sensor FOV looks over the Earth limb into deep space. No ground intercept exists.
2. **$\Delta = 0$ (Horizon Tangent)**: The ray grazes the horizon tangentially.
3. **$\Delta > 0$ (Ground Intercept)**: The line intersects the ellipsoid in two points.
   - For a forward intercept ($d > 0$), the ray must point toward the Earth, which requires $B < 0$. If $B \ge 0$, the Earth is behind the sensor ray.
   - The first intersection point (entry onto Earth's surface) corresponds to the smaller positive root:
     $$d = \frac{-B - \sqrt{\Delta}}{2A}$$
   - The ground intersection point in ECEF is:
     $$\mathbf{p}_{\text{ground}} = \mathbf{s} + d \, \hat{\mathbf{u}}$$
   - Slant range is simply: $\rho = d$.

---

## 4. Geodetic Coordinate Conversions (Bowring's Algorithm)

### 4.1 ECEF to Geodetic $(\phi, \lambda, h)$
Converting Cartesian coordinates $(x, y, z)$ to geodetic latitude $\phi$, geodetic longitude $\lambda$, and height above ellipsoid $h$ without transcendentally slow iterations is achieved via **Bowring's closed-form algorithm** (Bowring, 1976 / 1985).

```
Input: ECEF coordinates x, y, z (meters)
Output: Geodetic latitude φ (rad), longitude λ (rad), altitude h (meters)
```

1. **Longitude**:
   $$\lambda = \text{atan2}(y, x)$$
2. **Horizontal distance**:
   $$p = \sqrt{x^2 + y^2}$$
   *Edge case*: If $p < 10^{-6}\text{ m}$ (near pole), $\lambda = 0$, $\phi = \frac{\pi}{2} \text{sign}(z)$, $h = |z| - b$.
3. **Parametric latitude auxiliary angle**:
   $$\theta = \text{atan2}(z \cdot a, \, p \cdot b)$$
4. **Geodetic latitude**:
   $$\phi = \text{atan2}\left( z + e'^2 \, b \, \sin^3\theta, \, p - e^2 \, a \, \cos^3\theta \right)$$
   *(Note: For sub-millimeter precision at all orbital altitudes, one optional refinement iteration $\theta = \text{atan2}((1-f)\sin\phi, \cos\phi)$ can be executed, but Bowring's primary formula is already accurate to $< 10^{-10}\text{ m}$ for $h < 1000\text{ km}$.)*
5. **Prime Vertical Radius of Curvature**:
   $$N(\phi) = \frac{a}{\sqrt{1 - e^2 \sin^2\phi}}$$
6. **Height above ellipsoid**:
   $$h = \frac{p}{\cos\phi} - N(\phi) \quad \text{if } |\phi| < \frac{\pi}{4}$$
   $$h = \frac{z}{\sin\phi} - N(\phi)(1 - e^2) \quad \text{if } |\phi| \ge \frac{\pi}{4}$$

### 4.2 Geodetic $(\phi, \lambda, h)$ to ECEF
The forward transformation is exact and closed-form:
$$N(\phi) = \frac{a}{\sqrt{1 - e^2 \sin^2\phi}}$$
$$x = (N(\phi) + h) \cos\phi \cos\lambda$$
$$y = (N(\phi) + h) \cos\phi \sin\lambda$$
$$z = \left( N(\phi)(1 - e^2) + h \right) \sin\phi$$

---

## 5. Derived Ground & Optical Metrics

### 5.1 Sub-Satellite Point (SSP)
The sub-satellite point is the orthogonal projection of the satellite position onto the WGS84 ellipsoid ($h = 0$):
1. Compute $(\phi_{\text{sat}}, \lambda_{\text{sat}}, h_{\text{sat}})$ from $\mathbf{s}_{\text{ECEF}}$ using Bowring's method.
2. $\phi_{\text{ssp}} = \phi_{\text{sat}}$, $\lambda_{\text{ssp}} = \lambda_{\text{sat}}$.
3. The Cartesian ECEF position of the SSP is obtained by evaluating forward geodetic conversion with $h = 0$:
   $$\mathbf{p}_{\text{ssp}} = \begin{bmatrix} N(\phi_{\text{ssp}}) \cos\phi_{\text{ssp}} \cos\lambda_{\text{ssp}} \\ N(\phi_{\text{ssp}}) \cos\phi_{\text{ssp}} \sin\lambda_{\text{ssp}} \\ N(\phi_{\text{ssp}})(1 - e^2) \sin\phi_{\text{ssp}} \end{bmatrix}$$

### 5.2 Surface Normal & Local Angles
At any ground intersection point $\mathbf{p} = [p_x, p_y, p_z]^T$ on the WGS84 surface:
1. **Ellipsoidal Normal Vector**:
   $$\mathbf{n} = \begin{bmatrix} \frac{2 p_x}{a^2} \\ \frac{2 p_y}{a^2} \\ \frac{2 p_z}{b^2} \end{bmatrix}, \quad \hat{\mathbf{n}} = \frac{\mathbf{n}}{\|\mathbf{n}\|}$$
2. **Local Incidence Angle ($\theta_{\text{inc}}$)**:
   Angle between incoming optical ray ($-\hat{\mathbf{u}}$) and surface outward normal $\hat{\mathbf{n}}$:
   $$\cos\theta_{\text{inc}} = -\hat{\mathbf{u}} \cdot \hat{\mathbf{n}}, \quad \theta_{\text{inc}} = \arccos(\operatorname{clip}(-\hat{\mathbf{u}} \cdot \hat{\mathbf{n}}, -1.0, 1.0))$$
3. **Local Elevation Angle ($\theta_{\text{elev}}$)**:
   Ground observer elevation looking up at the satellite:
   $$\theta_{\text{elev}} = 90^\circ - \theta_{\text{inc}}$$
4. **Off-Nadir Angle ($\eta$)**:
   Angle between the optical ray $\hat{\mathbf{u}}$ and Nadir unit vector $\hat{\mathbf{z}}_{\text{vvlh}}$:
   $$\cos\eta = \hat{\mathbf{u}} \cdot \hat{\mathbf{z}}_{\text{vvlh}}, \quad \eta = \arccos(\operatorname{clip}(\hat{\mathbf{u}} \cdot \hat{\mathbf{z}}_{\text{vvlh}}, -1.0, 1.0))$$

---

## 6. Software Architecture & Python Implementation

```python
# src/attitude_designer/geometry/wgs84.py
import numpy as np
from dataclasses import dataclass
from typing import Optional

# WGS84 Standard Constants
WGS84_A: float = 6378137.0              # Semi-major axis [m]
WGS84_F: float = 1.0 / 298.257223563   # Flattening
WGS84_B: float = WGS84_A * (1.0 - WGS84_F)  # Semi-minor axis [m]
WGS84_E2: float = 2.0 * WGS84_F - WGS84_F**2  # First eccentricity squared
WGS84_E_PRIME2: float = (WGS84_A**2 - WGS84_B**2) / (WGS84_B**2)  # Second eccentricity squared

@dataclass(frozen=True)
class GroundIntersection:
    intercept_ecef: np.ndarray  # Shape (3,), [m]
    lat_deg: float              # Geodetic latitude [-90, +90]
    lon_deg: float              # Geodetic longitude [-180, +180]
    slant_range_km: float       # Distance from satellite to ground [km]
    off_nadir_deg: float        # Off-nadir angle [deg]
    incidence_deg: float        # Local incidence angle [deg]
    elevation_deg: float        # Elevation from ground [deg]

def intersect_ray_wgs84(
    sat_ecef: np.ndarray,
    ray_ecef: np.ndarray,
    vvlh_nadir: Optional[np.ndarray] = None,
) -> Optional[GroundIntersection]:
    """Compute exact intersection of ray from satellite with WGS84 ellipsoid.
    
    Parameters
    ----------
    sat_ecef : np.ndarray
        Spacecraft position in ECEF [m], shape (3,)
    ray_ecef : np.ndarray
        Unit direction vector in ECEF, shape (3,)
    vvlh_nadir : np.ndarray, optional
        Unit nadir vector in ECEF for off-nadir angle computation
        
    Returns
    -------
    Optional[GroundIntersection]
        Intersection object if ray hits Earth; None if ray misses horizon.
    """
    sx, sy, sz = sat_ecef
    ux, uy, uz = ray_ecef
    
    a2 = WGS84_A**2
    b2 = WGS84_B**2
    
    # Quadratic coefficients: A*d^2 + B*d + C = 0
    A = (ux**2 + uy**2) / a2 + (uz**2) / b2
    B = 2.0 * ((sx * ux + sy * uy) / a2 + (sz * uz) / b2)
    C = (sx**2 + sy**2) / a2 + (sz**2) / b2 - 1.0
    
    # Ray must be pointing generally toward Earth
    if B >= 0.0:
        return None
        
    discriminant = B**2 - 4.0 * A * C
    if discriminant < 0.0:
        return None  # Ray misses Earth limb
        
    d = (-B - np.sqrt(discriminant)) / (2.0 * A)
    if d <= 0.0:
        return None
        
    p_ecef = sat_ecef + d * ray_ecef
    lat_rad, lon_rad, _ = ecef_to_geodetic(p_ecef)
    
    # Surface normal
    n = np.array([2.0 * p_ecef[0] / a2, 2.0 * p_ecef[1] / a2, 2.0 * p_ecef[2] / b2])
    n_unit = n / np.linalg.norm(n)
    
    cos_inc = np.clip(-np.dot(ray_ecef, n_unit), -1.0, 1.0)
    inc_deg = float(np.degrees(np.arccos(cos_inc)))
    elev_deg = 90.0 - inc_deg
    
    if vvlh_nadir is not None:
        cos_nadir = np.clip(np.dot(ray_ecef, vvlh_nadir), -1.0, 1.0)
        off_nadir_deg = float(np.degrees(np.arccos(cos_nadir)))
    else:
        off_nadir_deg = 0.0
        
    return GroundIntersection(
        intercept_ecef=p_ecef,
        lat_deg=float(np.degrees(lat_rad)),
        lon_deg=float(np.degrees(lon_rad)),
        slant_range_km=float(d / 1000.0),
        off_nadir_deg=off_nadir_deg,
        incidence_deg=inc_deg,
        elevation_deg=elev_deg,
    )

def ecef_to_geodetic(ecef: np.ndarray) -> tuple[float, float, float]:
    """Convert ECEF Cartesian coordinates (m) to geodetic (lat, lon, alt) via Bowring."""
    x, y, z = ecef[0], ecef[1], ecef[2]
    p = np.hypot(x, y)
    
    if p < 1e-6:
        # Polar singularity
        lat = np.pi / 2.0 if z >= 0 else -np.pi / 2.0
        lon = 0.0
        alt = abs(z) - WGS84_B
        return lat, lon, alt
        
    lon = np.arctan2(y, x)
    theta = np.arctan2(z * WGS84_A, p * WGS84_B)
    
    lat = np.arctan2(
        z + WGS84_E_PRIME2 * WGS84_B * (np.sin(theta)**3),
        p - WGS84_E2 * WGS84_A * (np.cos(theta)**3)
    )
    
    sin_lat = np.sin(lat)
    N = WGS84_A / np.sqrt(1.0 - WGS84_E2 * (sin_lat**2))
    
    if abs(lat) < np.pi / 4.0:
        alt = p / np.cos(lat) - N
    else:
        alt = z / sin_lat - N * (1.0 - WGS84_E2)
        
    return lat, lon, alt

def geodetic_to_ecef(lat_rad: float, lon_rad: float, alt_m: float) -> np.ndarray:
    """Convert geodetic coordinates to ECEF Cartesian vector (m)."""
    sin_lat = np.sin(lat_rad)
    cos_lat = np.cos(lat_rad)
    sin_lon = np.sin(lon_rad)
    cos_lon = np.cos(lon_rad)
    
    N = WGS84_A / np.sqrt(1.0 - WGS84_E2 * (sin_lat**2))
    x = (N + alt_m) * cos_lat * cos_lon
    y = (N + alt_m) * cos_lat * sin_lon
    z = (N * (1.0 - WGS84_E2) + alt_m) * sin_lat
    return np.array([x, y, z], dtype=np.float64)
```

---

## 7. Numerical Verification Benchmarks

| Test Scenario | Inputs | Expected Output | Tolerance |
|:---|:---|:---|:---|
| **Equatorial Nadir Intersection** | Sat at $(6938137\text{ m}, 0, 0)$, Ray $(-1, 0, 0)$ | Ground intercept $(6378137\text{ m}, 0, 0)$, $d = 560\text{ km}$, $\text{lat}=0^\circ, \text{lon}=0^\circ$ | Position $< 1\text{ mm}$, Range $< 1\text{ mm}$ |
| **Polar Nadir Intersection** | Sat at $(0, 0, 6916752.314\text{ m})$, Ray $(0, 0, -1)$ | Ground intercept $(0, 0, 6356752.314\text{ m})$, $d = 560\text{ km}$, $\text{lat}=90^\circ, \text{lon}=0^\circ$ | Position $< 1\text{ mm}$, Range $< 1\text{ mm}$ |
| **Roundtrip Bowring Inversion** | $(x, y, z) \to (\phi, \lambda, h) \to (x', y', z')$ for $h \in [0, 1000\text{ km}]$ | $\max \|(x', y', z') - (x, y, z)\| < 10^{-6}\text{ m}$ | $< 1\text{ \mu m}$ |
| **Limb Grazing Horizon Ray** | Tangent line from $561\text{ km}$ SSO | $\Delta \approx 0$, $d = \sqrt{r^2 - a^2}$, $\theta_{\text{elev}} = 0^\circ$ | $\Delta \ge 0$, $\theta_{\text{elev}} < 0.01^\circ$ |
| **Deep Space Miss** | Ray directed outward $(+1, 0, 0)$ | $\Delta < 0$ or $B \ge 0 \implies$ returns `None` | Exact `None` |
| **Zero-Altitude Ground Track** | SSP computed for 561 km orbit | $h_{\text{ssp}} \equiv 0.0\text{ m}$ | $|h_{\text{ssp}}| < 1\text{ mm}$ |

