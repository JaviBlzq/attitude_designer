---
title: 2D Geographic Ground Track View
category: Visualization & Validation
tags: [ground-track, 2d-map, antimeridian, footprints, offline, cartography, v4]
summary: Operational guide for the 2D equirectangular ground track map, offline coastlines, and antimeridian splitting.
---

# 2D Geographic Ground Track View

## 1. Overview & Operational Role

> [!NOTE]
> **Implemented in v4 Phase 7**: `GroundTrackMapWidget` consumes the published
> `MissionSolution` only. Pan, zoom, layer and trail operations never run the
> mission solver or change the project revision.

The **2D Ground View** provides an equirectangular cartographic display of the spacecraft mission pass over Earth:
- **Projection**: Equirectangular (Plate Carrée), Longitude $[-180^\circ, +180^\circ]$, Latitude $[-90^\circ, +90^\circ]$.
- **Offline Autonomy**: High-speed offline rendering using embedded Natural Earth vector coastlines (`coastlines_110m.npz`). Operates with zero network connectivity.
- **Renderer**: Native Matplotlib canvas integrated into PySide6 with blitted time cursors for locked 60 FPS playback.

```mermaid
graph LR
    A[Orbit Ephemeris: lat, lon] --> B[Ground Track LineString]
    C[Antimeridian Splitter: ±180°] --> B
    D[Sensor Footprints: 4 Vertices] --> E[Dynamic Footprint Patch]
    B --> F[2D Map Display]
    E --> F
```

---

## 2. Antimeridian ($\pm 180^\circ$) Handling

When the orbit track or sensor footprint crosses the International Date Line ($\lambda = \pm 180^\circ$), longitudes jump between $+180^\circ$ and $-180^\circ$.

The 2D map engine detects $|\Delta \lambda| > 180^\circ$ and splits the curve into two disjoint segments at the exact crossing latitude:
$$\phi_{\text{cross}} = \phi_k + \frac{180^\circ \operatorname{sign}(\lambda_k) - \lambda_k}{(\lambda_{k+1} \mp 360^\circ) - \lambda_k} (\phi_{k+1} - \phi_k)$$

This completely eliminates horizontal cross-map wrap streaks.

---

## 3. Visual Layers & Toolbar Controls

### 3.1 Displayed Elements
- **Sub-Satellite Point (SSP)**: Bright yellow marker with heading direction arrow indicating satellite nadir position.
- **Ground Track**: Cyan polyline (solid for past trajectory, dashed for future pass).
- **Instantaneous Footprint**: Emerald green polygon patch ($\alpha = 0.25$) showing optical coverage.
- **Swath Corridor Ribbon**: Translucent cyan envelope accumulating pass coverage.

### 3.2 Navigation Actions
- `[ ⊕ Fit Orbit ]`: Centers and zooms viewport to fit the complete orbital ground track.
- `[ ⊙ Fit Footprint ]`: Zooms into the local $200\text{ km} \times 200\text{ km}$ area surrounding current footprint to inspect FMC dwell.
- `[ 🌐 Global Map ]`: Resets extents to full $[-180, +180] \times [-90, +90]$ world view.
- `[ 🗑 Clear Trail ]`: Flushes accumulated swath corridor polygons.
