---
title: Mission Geometry & WGS84 Ellipsoidal Transformations
category: Mission Geometry
tags: [wgs84, geodesy, bowring, ray-tracing, ellipsoid, coordinates, v4]
summary: Technical formulation of WGS84 ellipsoid geometry, closed-form quadratic ray-ellipsoid intersection, and Bowring geodetics.
---

# Mission Geometry & WGS84 Ellipsoid

## 1. The WGS84 Reference Ellipsoid

The terrestrial geometry engine models Earth as the standard oblate spheroid defined by NGA.STND.0036_1.0.0_WGS84:
$$\frac{x^2 + y^2}{a^2} + \frac{z^2}{b^2} = 1$$
- **Semi-major axis (Equatorial)**: $a = 6378137.0\text{ m}$
- **Reciprocal flattening**: $1/f = 298.257223563$
- **Semi-minor axis (Polar)**: $b = a(1 - f) = 6356752.314245179\text{ m}$
- **First eccentricity squared**: $e^2 = 2f - f^2 \approx 6.69437999014 \times 10^{-3}$
- **Second eccentricity squared**: $e'^2 = \frac{a^2 - b^2}{b^2} \approx 6.73949674228 \times 10^{-3}$

Spherical Earth simplifications are strictly eliminated; all optical boresight lines of sight, corner rays, and sub-satellite points are projected onto this ellipsoidal model.

---

## 2. Closed-Form Quadratic Ray-Ellipsoid Intersection

Given the spacecraft optical nodal position $\mathbf{s} = [s_x, s_y, s_z]^T$ in ECEF and a unit line-of-sight direction vector $\hat{\mathbf{u}} = [u_x, u_y, u_z]^T$, any point along the ray is parameterized by distance $d > 0$:
$$\mathbf{r}(d) = \mathbf{s} + d \hat{\mathbf{u}}$$

Substituting into the ellipsoid surface equation yields the exact quadratic:
$$A d^2 + B d + C = 0$$
where:
$$A = \frac{u_x^2 + u_y^2}{a^2} + \frac{u_z^2}{b^2}$$
$$B = 2\left(\frac{s_x u_x + s_y u_y}{a^2} + \frac{s_z u_z}{b^2}\right)$$
$$C = \frac{s_x^2 + s_y^2}{a^2} + \frac{s_z^2}{b^2} - 1.0$$

### Root Analysis & Physical Regimes
- If $B \ge 0$: Ray points away from Earth $\implies$ no intersection.
- $\Delta = B^2 - 4AC$:
  - $\Delta < 0$: Ray misses Earth limb into deep space (`NO_INTERSECTION`).
  - $\Delta = 0$: Tangent grazing ray at the horizon.
  - $\Delta > 0$: Ray pierces the surface. The entry point is the smaller positive root:
    $$d = \frac{-B - \sqrt{\Delta}}{2A}$$
- Ground intercept in ECEF: $\mathbf{p}_{\text{ground}} = \mathbf{s} + d \hat{\mathbf{u}}$.

---

## 3. Bowring's Geodetic Coordinate Conversion

Cartesian ECEF coordinates $(x, y, z)$ are converted to geodetic latitude $\phi$, longitude $\lambda$, and height above ellipsoid $h$ via **Bowring's closed-form method** with fixed-point latitude refinement:

1. $\lambda = \operatorname{atan2}(y, x)$
2. $p = \sqrt{x^2 + y^2}$. If $p < 10^{-6}\text{ m}$ (polar singularity branch): $\lambda = 0, \phi = \frac{\pi}{2}\operatorname{sign}(z), h = |z| - b$.
3. Parametric latitude auxiliary angle: $\theta = \operatorname{atan2}(z \cdot a, \, p \cdot b)$
4. Geodetic latitude:
   $$\phi = \operatorname{atan2}\left( z + e'^2 b \sin^3\theta, \, p - e^2 a \cos^3\theta \right)$$
5. Prime vertical curvature radius: $N(\phi) = \frac{a}{\sqrt{1 - e^2 \sin^2\phi}}$
6. Ellipsoidal height:
   $$h = \frac{p}{\cos\phi} - N(\phi) \quad (|\phi| < 45^\circ) \quad \text{or} \quad h = \frac{z}{\sin\phi} - N(\phi)(1 - e^2) \quad (|\phi| \ge 45^\circ)$$

This method guarantees $< 1\text{ \mu m}$ roundtrip precision from sea level to $2000\text{ km}$ orbital altitude.
