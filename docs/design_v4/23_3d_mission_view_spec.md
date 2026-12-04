# 23 — 3D Mission View & Space Environment Specification

## 1. Overview & Architectural Transition

In v3, the 3D viewer was an isolated CAD inspector displaying the spacecraft structural body with vector arrows in an abstract black void.

In `STK Attitude Designer v4`, this viewer evolves into the **3D Mission View**—a fully contextualized space environment displaying:
1. The **WGS84 Earth Globe** (oblate ellipsoid with offline coastlines and lat/lon grid).
2. The **3D Orbital Trajectory** in Earth-Centered, Earth-Fixed (ECEF) coordinates.
3. The **Satellite 3D Model**, dynamically translated along the orbit and rotated by the composed mission attitude ($\mathbf{R}_{\text{final}}$).
4. The **Optical Sensor Frustum**, a translucent 3D pyramid or cone projecting from the satellite down to the Earth's surface.
5. The **Ground Footprint Surface Patch**, conforming to the curved ellipsoidal surface.

```
                      [ Satellite Body at r_sat(t) ]
                                    /|\
                                   / | \
                                  /  |  \
                                 /   |   \  Optical Frustum (Translucent Cyan)
                                /    |    \
                               /     |     \
                              /      ▼      \
     ────────────────────────[ Ground Footprint ]──────────────────────── WGS84 Surface
                                    SSP
```

---

## 2. 3D Technology Decision for Phase 7

Per project requirements, the native desktop rendering engine is strictly preserved:
- **Renderer**: **PyVista / VTK** (`QtInteractor`).
- **Out of Scope for Phase 7**: Browser WebGL engines, Qt WebEngine, and CesiumJS bridges are explicitly deferred.
- **Renderer-Independent Data Boundary**: The 3D view layer consumes pre-computed arrays from `MissionSolution`:
  - Spacecraft ECEF position $\mathbf{s}_{\text{ECEF}}(t)$
  - Composed Body-to-ECEF rotation matrix $\mathbf{R}_{\text{body}\to\text{ECEF}}(t)$
  - Instantaneous sensor ray intercepts $\mathbf{p}_{\text{ground}, i}(t)$
  - Orbit path polyline $\mathbf{r}_{\text{ECEF}}(0 \dots N)$

The 3D renderer never performs ray-tracing, astrodynamics, or frame conversions.

---

## 3. Earth Visual Design: Clean Engineering Aesthetics

Rather than seeking photorealistic textures requiring multi-gigabyte downloads or active internet connections, v4 implements a **clean, dark-mode engineering aesthetic**:

1. **WGS84 Oblate Ellipsoid Mesh**:
   - Built using standard VTK parametric ellipsoid with semi-major axis $a = 6378.137\text{ km}$ and semi-minor axis $b = 6356.752\text{ km}$.
   - Shaded with a deep slate/navy diffuse material (`#161d27`, specular $0.15$, ambient $0.25$).
2. **Offline Coastline Vector Drape**:
   - Pre-packaged Natural Earth 1:110m vector contours projected onto the WGS84 ellipsoid surface.
   - Rendered as a subtle line network in slate blue (`#334155`).
3. **Reference Rings & Grid**:
   - **Equatorial Ring**: Solid cyan line (`#38bdf8`, width $1.5\text{ pt}$) at $0^\circ$ latitude.
   - **Prime Meridian (Greenwich)**: Subtle dashed line at $0^\circ$ longitude.
   - **Parallels & Meridians**: Subtle dashed grid lines every $30^\circ$ (`#1e293b`).

---

## 4. Optical Sensor Frustum & Surface Footprint

The payload field of view is visualized as a physical optical beam traversing space:

### 4.1 Frustum Geometry
- **Rectangular FOV**:
  - Constructed as a 4-sided pyramid whose apex sits at the satellite payload origin $\mathbf{s}_{\text{sensor, ECEF}}(t)$ and whose 4 base vertices connect to the WGS84 ground intercepts $\mathbf{p}_{\text{ground}, i}(t)$.
  - Sides are rendered with a translucent cyan surface fill (`#0284c7`, opacity $\alpha = 0.20$) and bright cyan edges (`#38bdf8`, width $1.2\text{ pt}$).
- **Conical FOV**:
  - Formed by a 32-sided faceted cone connecting the satellite origin to the perimeter ground intercepts.
- **Boresight Ray**:
  - Rendered as a distinct solid yellow ray (`#facc15`, width $2.0\text{ pt}$) extending from payload origin to the boresight intercept.

### 4.2 Horizon Limb Escape (Off-Earth Ray Handling)
When the satellite rolls or pitches to steep angles where rays miss the Earth limb ($\Delta < 0$):
- The frustum edges do not project to infinity; they truncate at a fixed horizon standoff distance ($2000\text{ km}$).
- Frustum edge colors transition dynamically from cyan to warning amber (`#f59e0b`).
- The ground footprint polygon is smoothly hidden.

### 4.3 Ground Footprint Surface Patch
- The intersection of the frustum with the curved Earth forms a surface patch triangulated directly from the ellipsoidal boundary points.
- Highlighted with a luminous emerald green perimeter (`#10b981`, line width $2.5\text{ pt}$) and semi-transparent fill ($\alpha = 0.30$).

---

## 5. Layer Visibility Toggles & Default Profile

To avoid visual clutter while providing deep diagnostics on demand, layer visibility is organized into a clean toolbar toggle system:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 3D LAYERS: [✔ Earth] [✔ Orbit] [✔ Satellite] [✔ Frustum] [✔ Footprint] │ [⚑ Triads ▼]  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

### 5.1 Default Profile
To keep the primary display uncluttered and focused on mission geometry:

| Layer Element | Default State | Justification |
|:---|:---|:---|
| **WGS84 Earth Globe** | **ON** | Core planetary reference. |
| **Orbit Polyline** | **ON** | Essential context for satellite motion. |
| **Satellite 3D Body** | **ON** | Shows physical orientation and attitude maneuvers. |
| **Sensor Optical Frustum** | **ON** | Visualizes payload line of sight and ground intersection. |
| **Ground Footprint Patch** | **ON** | Essential for observing FMC slowdown and ground dwell. |
| **Spacecraft Body Triad ($X, Y, Z$)** | **OFF** | Clutters view at orbital scale; enabled for close-up inspection. |
| **VVLH Reference Triad** | **OFF** | Secondary reference; enabled during attitude tuning. |
| **Sub-Satellite Ground Track** | **OFF** | Better inspected on 2D map; available on demand. |
| **Reaction Wheel Spin Vectors** | **OFF** | ADCS diagnostic; inspected in Spacecraft tab. |

---

## 6. Six Standard Camera Presets

A dedicated camera toolbar provides instant, reproducible viewpoints:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ PRESETS: [ 🌍 Earth Overview ] [ 🛰 Follow Sat ] [ 📐 Orbit Plane ] [ ⬇ Nadir ] [ 🔭 Payload ] [ 🔍 Close-up ] │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

1. **`[ 🌍 Earth Overview ]`**:
   - Deep-space orthographic/perspective camera positioned at $4 \times R_\oplus$, looking at Earth center.
   - Shows full orbital revolution and global ground coverage.
2. **`[ 🛰 Follow Satellite ]`**:
   - Chase-cam positioned $50\text{ km}$ behind and $20\text{ km}$ above the satellite in the instantaneous VVLH frame.
   - Smoothly tracks satellite motion along the orbit while preserving relative camera offset. Camera movement is purely observational and alters zero physics.
3. **`[ 📐 Orbit Plane ]`**:
   - Camera aligned with the orbital angular momentum vector $\mathbf{h} = \mathbf{r} \times \mathbf{v}$, viewing the orbital ellipse edge-on.
4. **`[ ⬇ Nadir View ]`**:
   - Camera positioned above the satellite, looking directly down toward Earth center along $-\mathbf{r}_{\text{sat}}$.
5. **`[ 🔭 Payload / Boresight View ]`**:
   - Camera placed at the payload optical nodal point looking along the instantaneous optical boresight.
   - Direct "pilot's view" of the Earth surface passing underneath, demonstrating footprint slowdown during FMC.
6. **`[ 🔍 Spacecraft Close-up ]`**:
   - Camera zoomed closely ($5\text{ m}$) onto the satellite structural body. Automatically sets visual scale to $1:1$ for detailed inspection of solar panels, antennas, and canted reaction wheels.

---

## 7. GPU Performance & Transform Caching Architecture

During real-time playback or high-speed scrubbing, re-creating 3D meshes (Earth, orbit polyline, CAD models) on every frame causes catastrophic GPU memory allocation and stuttering.

### 7.1 Matrix Transform Caching Pattern
```python
class Mission3DView(QWidget):
    def update_time_step(self, k: int, solution: MissionSolution):
        """Ultra-fast 60 FPS update using user transform matrices without mesh recreation."""
        # 1. Update satellite position & attitude via 4x4 matrix
        t_matrix = vtk.vtkMatrix4x4()
        r_ecef = solution.final_attitude.body_to_vvlh[k] # Composed attitude
        pos_ecef = solution.orbit.r_ecef_m[k] / 1000.0   # Scale to km

        # Populate 4x4 transform
        # ...
        self.satellite_actor.SetUserMatrix(t_matrix)

        # 2. Update dynamic frustum polydata points (5 points: 1 apex + 4 corners)
        self.frustum_points.SetPoint(0, pos_ecef)
        for i in range(4):
            corner = solution.mission_geometry.footprints[k].corners_ecef_km[i]
            self.frustum_points.SetPoint(i + 1, corner)
        self.frustum_polydata.Modified()

        # 3. Update camera if in Follow Satellite mode
        if self.camera_mode == CameraMode.FOLLOW_SATELLITE:
            self._update_chase_camera(pos_ecef, solution.orbit.r_ecef_to_vvlh[k])

        self.interactor.Render()
```

- **Static Geometry**: WGS84 ellipsoid, coastlines, and orbit polyline are uploaded to GPU once at calculation time.
- **Dynamic Updates**: Satellite position and attitude are updated via `SetUserMatrix()`. Frustum vertices are updated in-place on a fixed 5-point `vtkPolyData`.
- **Benchmark Target**: Less than $8\text{ ms}$ per frame update, guaranteeing smooth 60 FPS rendering.
