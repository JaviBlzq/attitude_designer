# STK Attitude Designer v4.0 — Authoritative References & Scientific Citations

**Document ID**: `DES-V4-02`  
**Status**: Approved Specification  
**Target Release**: v4.0.0  

---

## 1. Primary Astrodynamics & Orbit Propagation References

### Ref 01: SGP4 Theory & TLE Semantics
* **Title**: *Revisiting Spacetrack Report #3: Rev 2* (AIAA 2006-6753)
* **Authors**: David A. Vallado, Paul Crawford, Richard Hujsak, T.S. Kelso (2006)
* **Publisher / URL**: [CelesTrak AIAA 2006-6753](https://celestrak.org/publications/AIAA/2006-6753/)
* **Supported Capabilities**:
  * SGP4 mathematical formulation for Two-Line Element (TLE) propagation.
  * Internal gravitation models (WGS72 canonical constants vs. WGS84).
  * True Equator, Mean Equinox (TEME) frame output definition.
  * Reference implementation test vectors (test satellites 00005, 06251, 25544).

### Ref 02: Space-Track Standard Operations
* **Title**: *Spacetrack Report No. 3: Models for Propagation of NORAD Element Sets*
* **Authors**: Felix R. Hoots, Ronald L. Roehrich (1980)
* **Publisher / URL**: [Space-Track.org](https://www.space-track.org/) / Project Pluto Archive
* **Supported Capabilities**:
  * Original mathematical derivations of secular and periodic gravitational perturbations ($J_2, J_3, J_4$), atmospheric drag parameter $B^*$, and atmospheric density scale heights.

### Ref 03: Comprehensive Astrodynamics Textbook
* **Title**: *Fundamentals of Astrodynamics and Applications* (4th Edition)
* **Author**: David A. Vallado (2013)
* **Publisher**: Microcosm Press / Springer, ISBN 978-1881883180
* **Supported Capabilities**:
  * Two-body Keplerian orbit propagation (Kepler's Equation solve via Newton-Raphson, Algorithm 2, pp. 65–75).
  * Coordinate transformations: ECI, TEME, PEF, ECEF/ITRF (Algorithm 24, pp. 228–235).
  * Sidereal time calculation: Greenwich Mean Sidereal Time (GMST82, pp. 187–192).

---

## 2. Geodesy & Earth Ellipsoid Standards

### Ref 04: WGS84 Definitive Specification
* **Title**: *Department of Defense World Geodetic System 1984: Its Definition and Relationships with Local Geodetic Systems* (NGA.STND.0036_1.0.0_WGS84 / NIMA TR8350.2)
* **Author**: National Geospatial-Intelligence Agency (NGA) Standardization Document (2014)
* **Publisher / URL**: [NGA Office of Geomatics](https://earth-info.nga.mil/)
* **Supported Capabilities**:
  * Standard defining parameters:
    * Semi-major axis: $a = 6378137.0\text{ m}$
    * Reciprocal flattening: $1/f = 298.257223563$
    * Derived semi-minor axis: $b = a(1 - f) = 6356752.314245\text{ m}$
    * First eccentricity squared: $e^2 = 2f - f^2 = 6.69437999014 \times 10^{-3}$
    * Nominal Earth rotation rate: $\omega_\oplus = 7.2921151467 \times 10^{-5}\text{ rad/s}$
    * Earth gravitational parameter: $\mu_\oplus = 3.986004418 \times 10^{14}\text{ m}^3/\text{s}^2$

### Ref 05: Closed-Form Geodetic Transformation
* **Title**: *Transformation from Cartesian to Geodetic Coordinates Accelerated by Halley's Method* & *The Vector Form of Bowring's Formula*
* **Author**: B. R. Bowring (1976, Survey Review, 23:181, pp. 323–327; and 1985, Bulletin Géodésique, 59:1, pp. 1–7)
* **Supported Capabilities**:
  * Closed-form analytical conversion from Cartesian ECEF $(X, Y, Z)$ to geodetic latitude $\phi$, longitude $\lambda$, and height $h$.
  * Validation demonstrating $< 10^{-11}\text{ deg}$ latitude error and $< 1\text{ mm}$ height error across all orbital altitudes.

### Ref 06: Ray-Ellipsoid Intersection Mathematics
* **Title**: *Intersection of a Line and an Ellipsoid in 3D*
* **Author**: David Eberly (Geometric Tools, 2008 / 2021)
* **Publisher / URL**: [Geometric Tools Documentation](https://www.geometrictools.com/Documentation/IntersectionLineEllipsoid.pdf)
* **Supported Capabilities**:
  * Explicit vector formulation and quadratic discriminant $\Delta = B^2 - 4AC$ for intersecting a parametric 3D line with an arbitrary 3D ellipsoid.
  * Robust selection of entry root $d_1$ vs. exit root $d_2$.

---

## 3. Reference Frames & Coordinate Systems

### Ref 07: Astronomical Coordinate Systems & Time Scales
* **Title**: *IERS Conventions (2010)* (IERS Technical Note No. 36)
* **Authors**: Gérard Petit, Brian Luzum (eds.) (2010)
* **Publisher / URL**: [BKG / IERS](https://www.iers.org/IERS/EN/Publications/TechnicalNotes/tn36.html)
* **Supported Capabilities**:
  * Definition of International Celestial Reference System (ICRS) and International Terrestrial Reference Frame (ITRF).
  * Relationship between Julian Day, Terrestrial Time (TT), Universal Time (UT1), and Greenwich Mean Sidereal Time (GMST).

### Ref 08: Spacecraft Orbital Frames Standard
* **Title**: *Spacecraft Attitude Determination and Control*
* **Author**: James R. Wertz (ed.) (1978)
* **Publisher**: Kluwer Academic Publishers / Springer, ISBN 978-9027712042
* **Supported Capabilities**:
  * Chapter 2: Coordinate Systems and Reference Frames.
  * Reconciling Local Vertical, Local Horizontal (LVLH) vs. Vehicle Velocity, Local Horizontal (VVLH) vs. Radial, Transverse, Normal (RTN).
  * Exact transformation matrix from orbital position $\mathbf{r}$ and velocity $\mathbf{v}$ to the nadir-pointing VVLH frame ($\hat{\mathbf{Z}} = \text{Nadir}, \hat{\mathbf{X}} = \text{Velocity}, \hat{\mathbf{Y}} = \hat{\mathbf{Z}} \times \hat{\mathbf{X}}$).

---

## 4. Earth Observation Sensor & FMC Physics

### Ref 09: Image Motion & Forward Motion Compensation
* **Title**: *Space Mission Engineering: The New SMAD* (Chapter 9: Spacecraft Payload Design & Image Motion)
* **Authors**: James R. Wertz, David F. Everett, Jeffery J. Puschell (2011)
* **Publisher**: Microcosm Press, ISBN 978-1881883159
* **Supported Capabilities**:
  * Physics of optical smear in pushbroom and framing sensors.
  * Relationship between ground-relative footprint velocity $v_{\text{ground}}$, altitude $h$, and required pitch rate: $\omega_p = -\frac{v_{\text{ground}}}{h}$.
  * Slowdown factor definition for high-resolution Time Delay Integration (TDI) synchronization and camera dwell extension.

### Ref 10: Agile Earth Observation Spacecraft Attitude Control
* **Title**: *Spacecraft Dynamics and Control: An Engineering Approach*
* **Author**: Marcel J. Sidi (1997)
* **Publisher**: Cambridge University Press, ISBN 978-0521787802
* **Supported Capabilities**:
  * Chapter 7: Ground-Tracking and Scan Maneuvers for Earth-Observation Satellites.
  * Vectorial derivation of instantaneous line of sight (LOS) to a moving ground point.
  * Separation of body-rate kinematics from Euler angle derivatives under multi-axis rotations.

### Ref 11: Reaction Wheel Steering Dynamics
* **Title**: *Space Vehicle Dynamics and Control* (2nd Edition)
* **Author**: Bong Wie (2008)
* **Publisher**: AIAA Education Series, ISBN 978-1563479533
* **Supported Capabilities**:
  * Coupled rigid-body Euler equations with internal reaction wheel momentum $\mathbf{H}_{\text{rw}}$.
  * Moore-Penrose pseudo-inverse actuator allocation: $\boldsymbol{\tau}_{\text{wheel}} = -\mathbf{W}^+ \boldsymbol{\tau}_{\text{body}}$.
  * Wheel torque and angular momentum saturation margins during combined roll scanning and pitch FMC maneuvers.

