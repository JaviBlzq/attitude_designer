---
title: 3D Mission Environment View
category: Visualization & Validation
tags: [3d-view, pyvista, earth, orbit, frustum, vtk, camera, v4]
summary: Guide to the 3D space environment, WGS84 globe, dynamic sensor frustum, and camera presets in STK Attitude Designer v4.
---

# 3D Mission Environment View

## 1. Overview & Operational Role

> [!NOTE]
> **Implemented in v4 Phase 7**: `MissionViewer3D` consumes the published
> `MissionSolution`, caches static scene geometry and performs playback updates
> through actor matrices and in-place PolyData point updates.

The **3D Mission View** provides an interactive OpenGL visualization of the space mission environment rendered via PyVista / VTK (`QtInteractor`).

Unlike isolated CAD inspectors, the 3D Mission View positions the satellite in its true orbital context around Earth:
1. **WGS84 Earth Globe**: Oblate ellipsoid with offline coastlines, equator ring, and lat/lon reference grid.
2. **3D Orbit Path**: Continuous 3D polyline in Earth-Centered, Earth-Fixed (ECEF) coordinates.
3. **Dynamic Satellite Model**: 100 kg-class NewSpace satellite CAD model translated along the orbit and oriented by the composed mission attitude ($\mathbf{R}_{\text{final}}$).
4. **Optical Sensor Frustum**: Translucent 3D pyramid or cone projecting from payload origin to WGS84 surface.
5. **Surface Footprint**: Emerald green polygon patch conforming to the curved Earth.

```mermaid
graph TD
    A[MissionSolution Ephemeris] -->|ECEF Translation & Rotation| B[Satellite 3D CAD Actor]
    C[WGS84 Ellipsoid Parametric Mesh] --> D[3D PyVista Scene]
    A -->|Orbit Polyline| D
    B --> D
    E[Dynamic Frustum PolyData] --> D
    F[Surface Footprint Patch] --> D
```

---

## 2. Six Standard Camera Presets

Quickly re-orient the viewpoint using the camera toolbar:

1. **`[ 🌍 Earth Overview ]`**: Global deep-space perspective showing the full Earth globe and complete orbit ellipse.
2. **`[ 🛰 Follow Satellite ]`**: Chase camera tracking $50\text{ km}$ behind and $20\text{ km}$ above the spacecraft in the instantaneous VVLH frame. Tracks orbital flight without altering physics.
3. **`[ 📐 Orbit Plane ]`**: Aligned edge-on with the orbital angular momentum vector $\mathbf{h} = \mathbf{r} \times \mathbf{v}$.
4. **`[ ⬇ Nadir View ]`**: Positioned directly above satellite looking down along $-\mathbf{r}_{\text{sat}}$ toward Earth center.
5. **`[ 🔭 Payload View ]`**: Positioned at the optical entrance pupil looking along the boresight vector toward Earth.
6. **`[ 🔍 Spacecraft Close-up ]`**: 1:1 scale zoom ($5\text{ m}$) inspecting satellite bus, solar panels, and reaction wheels.

---

## 3. High-Performance Transform Caching

To guarantee locked 60 FPS playback without GPU memory stuttering:
- The static Earth ellipsoid, coastlines, and orbit polyline are uploaded to GPU memory once.
- The satellite pose is updated dynamically using `actor.SetUserMatrix()` (matrix multiplication in OpenGL).
- The optical frustum vertices are updated in-place on a pre-allocated 5-point `vtkPolyData` array.
