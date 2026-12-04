---
title: Orbit Propagation & Ephemeris Generation
category: Mission Geometry
tags: [orbit, sgp4, keplerian, ephemeris, tle, v4]
summary: Technical reference for SGP4 and two-body Keplerian orbit propagation engines in STK Attitude Designer v4.
---

# Orbit Propagation & Ephemeris Generation

## 1. Overview & Operational Role

In `STK Attitude Designer v4`, attitude synthesis is contextualized by orbital motion. The orbit engine generates the spacecraft position $\mathbf{r}(t)$ and velocity $\mathbf{v}(t)$, defines the local orbital reference frame (VVLH), and establishes the mission timebase.

The application implements two UI-independent propagation engines:
1. **SGP4 Analytical Propagator**: Primary engine for NORAD Two-Line Element (TLE) sets, incorporating $J_2, J_3, J_4$, atmospheric drag, and solar/lunar third-body gravitational perturbations.
2. **Two-Body Keplerian Propagator**: Preliminary mission design fallback solving Kepler's equation via Newton-Raphson.

```mermaid
graph TD
    A[Orbit Source: TLE / Keplerian] --> B[OrbitPropagator Engine]
    B --> C[TEME State Vector: r_teme, v_teme]
    C --> D[TEME to ECEF via GMST Rotation]
    D --> E[WGS84 Sub-Satellite Point: lat, lon, alt]
    D --> F[VVLH Local Orbital Triad: X_along, Y_cross, Z_nadir]
```

---

## 2. SGP4 Analytical Propagation Engine

The SGP4 engine wraps Brandon Rhodes' standard `sgp4` library using WGS72 gravitational constants matching NORAD ephemeris specifications.

### 2.1 TLE Format & Parsing
A standard Two-Line Element set comprises two 69-character lines:
```text
1 25544U 98067A   23264.44426574  .00014316  00000+0  25983-3 0  9993
2 25544  51.6433 211.2386 0004383 147.2458 285.9328 15.50058764416398
```
- **Validation**: Strict column structure, modulo-10 checksum validation, satellite catalog ID consistency across lines, and epoch day continuity.
- **Output Coordinates**: True Equator, Mean Equinox (TEME) frame in SI units ($\text{m}$, $\text{m/s}$).

---

## 3. Two-Body Keplerian Fallback Engine

For early-phase mission architecture where TLEs are not yet available, the two-body propagator evaluates unperturbed motion:
- **Orbital Elements**: Semi-major axis $a$, eccentricity $e$, inclination $i$, RAAN $\Omega$, argument of perigee $\omega$, and mean anomaly $M_0$.
- **Kepler's Equation Solve**:
  $$M(t) = M_0 + n (t - t_0) \quad \text{where } n = \sqrt{\frac{\mu}{a^3}}$$
  $$E - e \sin E = M(t)$$
  Solved to precision $|E_{k+1} - E_k| < 10^{-12}\text{ rad}$ using Newton-Raphson iteration.
- **True Anomaly ($\nu$)**:
  $$\nu = 2 \operatorname{atan2}\left(\sqrt{1+e}\sin(E/2), \, \sqrt{1-e}\cos(E/2)\right)$$

---

## 4. TEME to ECEF Transformation

SGP4 outputs states in the TEME frame. Transformation to Earth-Centered, Earth-Fixed (ECEF) coordinates accounts for Greenwich Mean Sidereal Time (GMST) and transport velocity:

$$\mathbf{r}_{\text{ECEF}}(t) = \mathbf{R}_z(\theta_{\text{GMST}}(t)) \, \mathbf{r}_{\text{TEME}}(t)$$
$$\mathbf{v}_{\text{ECEF}}(t) = \mathbf{R}_z(\theta_{\text{GMST}}(t)) \, \mathbf{v}_{\text{TEME}}(t) - \boldsymbol{\omega}_\oplus \times \mathbf{r}_{\text{ECEF}}(t)$$

where $\boldsymbol{\omega}_\oplus = [0, 0, 7.2921150 \times 10^{-5}]^T\text{ rad/s}$.

---

## 5. Built-In Mission Orbit Presets

| Preset Name | Altitude ($h$) | Inclination ($i$) | Period | Typical Mission Profile |
|:---|:---|:---|:---|:---|
| **SSO 561 km (10:30 LTDN)** | $561.0\text{ km}$ | $97.60^\circ$ | $95.8\text{ min}$ | Agile Earth Observation / Pushbroom |
| **SSO 705 km (Landsat/Sentinel)** | $705.0\text{ km}$ | $98.20^\circ$ | $98.8\text{ min}$ | Medium-Resolution Global Mapping |
| **ISS Orbit (410 km)** | $410.0\text{ km}$ | $51.64^\circ$ | $92.8\text{ min}$ | Low Inclination / Human Spaceflight |
| **Starlink VLEO (550 km)** | $550.0\text{ km}$ | $53.05^\circ$ | $95.6\text{ min}$ | Megaconstellation Broadband |
| **Molniya 63.4°** | $600 \times 39750\text{ km}$ | $63.43^\circ$ | $718\text{ min}$ | High-Latitude Arctic Communications |
| **Geostationary (GEO)** | $35786\text{ km}$ | $0.00^\circ$ | $1436\text{ min}$ | Equatorial Fixed-Point Broadcast |
