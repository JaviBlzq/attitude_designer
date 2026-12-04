# 22 — 2D Ground View Visual & Cartographic Specification

## 1. Overview & Operational Role

The **2D Ground View** is the primary visual interface for quantitative ground-relative mission analysis. While 3D views provide spatial orientation, the 2D cartographic map allows the operator to inspect exact geographic ground tracks, sensor swath envelopes, footprint dwell during Forward Motion Compensation (FMC), and territorial coverage.

### Key Architectural Constraints
1. **100% Offline Autonomy**: Uses embedded Natural Earth vector coastlines (`coastlines_110m.npz`). Zero network requests, zero web tile downloads (no Google Maps, OpenStreetMap, or Mapbox).
2. **Native Performance**: Implemented via Matplotlib `FigureCanvasQTAgg` with persistent cached backgrounds (`blit`) to achieve 60 FPS interactive playback scrubbing.
3. **Renderer Independence**: Consumes pure geodetic coordinates $(\phi, \lambda)$ from `MissionSolution.mission_geometry`. Never recalculates orbital kinematics or ray intersections.

---

## 2. Cartographic Frame & Visual Styling

The map employs a standard **Equirectangular (Plate Carrée) projection**:
- **X-Axis**: Geodetic Longitude $\lambda \in [-180.0^\circ, +180.0^\circ]$.
- **Y-Axis**: Geodetic Latitude $\phi \in [-90.0^\circ, +90.0^\circ]$.

```
 Lat
 +90 ┌──────────────────────────────────────────────────────────────────┐
     │                                                                  │
 +45 │   Coastlines (#2a374a)                                           │
     │   Ocean Background (#0a0d14)                                     │
   0 ├─────────────────────────[ Equator (#334155) ]────────────────────┤
     │                                                                  │
 -45 │                                                                  │
     │                                                                  │
 -90 └──────────────────────────────────────────────────────────────────┘
    -180              -90                0               +90             +180 Lon
```

### 2.1 Theme Palette & Contrast Standards
All colors are chosen to meet WCAG AA contrast standards against the dark aerospace workspace:

| Visual Element | Hex Color | Opacity ($\alpha$) | Stroke Width / Size | Notes |
|:---|:---|:---|:---|:---|
| **Ocean Canvas Background** | `#0a0d14` | $1.0$ | - | Ultra-dark navy base |
| **Land Polygon Fill** | `#161d27` | $1.0$ | - | Subtle dark slate landmasses |
| **Coastlines & Borders** | `#334155` | $0.85$ | $0.8\text{ pt}$ | Clean engineering vector contours |
| **Lat / Lon Grid (30° Spacing)** | `#1e293b` | $0.50$ | $0.5\text{ pt}$ | Dashed lines (`--`) |
| **Equator Line (0° Lat)** | `#475569` | $0.90$ | $1.0\text{ pt}$ | Solid reference line |
| **Past Ground Track** | `#0284c7` | $0.80$ | $1.5\text{ pt}$ | Solid deep sky blue |
| **Future Ground Track** | `#0284c7` | $0.35$ | $1.2\text{ pt}$ | Dashed blue polyline |
| **Sub-Satellite Point (SSP)** | `#facc15` | $1.0$ | Marker $8\text{ pt}$ | Bright yellow circle with crosshair |
| **Instantaneous Footprint Border** | `#10b981` | $1.0$ | $2.0\text{ pt}$ | Solid emerald green boundary |
| **Instantaneous Footprint Fill** | `#10b981` | $0.25$ | - | Translucent green polygon patch |
| **Boresight Ground Intercept** | `#34d399` | $1.0$ | Marker $5\text{ pt}$ | Central green crosshair |
| **Swath Corridor Ribbon** | `#0ea5e9` | $0.15$ | - | Translucent cyan accumulated corridor |

---

## 3. Antimeridian ($\pm 180^\circ$) Crossing & Splitting Algorithm

A frequent failure mode in naive geospatial tools is drawing horizontal streak lines when an orbital track or footprint crosses the International Date Line ($\lambda = \pm 180^\circ$), where raw longitudes jump discontinuously from $+179.9^\circ$ to $-179.9^\circ$.

### 3.1 Ground Track Line Splitting
Every continuous curve is segmented using an exact meridian boundary crossing detector:

```python
def split_track_at_antimeridian(
    lats: np.ndarray, lons: np.ndarray
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Split ground track polylines crossing the +/-180 degree meridian into disjoint segments."""
    segments = []
    curr_lats = [lats[0]]
    curr_lons = [lons[0]]

    for i in range(1, len(lons)):
        dlon = lons[i] - lons[i - 1]

        # Check for longitude wrap jump (> 180 degrees)
        if abs(dlon) > 180.0:
            sign = 1.0 if dlon < 0 else -1.0
            boundary_lon = sign * 180.0

            # Interpolate exact latitude at crossing
            fraction = (boundary_lon - lons[i - 1]) / (lons[i] - sign * 360.0 - lons[i - 1])
            lat_cross = lats[i - 1] + fraction * (lats[i] - lats[i - 1])

            # Terminate current segment at meridian boundary
            curr_lats.append(lat_cross)
            curr_lons.append(boundary_lon)
            segments.append((np.array(curr_lats), np.array(curr_lons)))

            # Begin next segment at opposite meridian boundary
            curr_lats = [lat_cross, lats[i]]
            curr_lons = [-boundary_lon, lons[i]]
        else:
            curr_lats.append(lats[i])
            curr_lons.append(lons[i])

    segments.append((np.array(curr_lats), np.array(curr_lons)))
    return segments
```

### 3.2 Footprint Polygon Splitting
When a sensor footprint spans across the $\pm 180^\circ$ meridian:
1. If $\max(\lambda_{\text{vertex}}) - \min(\lambda_{\text{vertex}}) > 180^\circ$:
   - The polygon is cut along $\lambda = 180^\circ$ into two sub-polygons:
     - East polygon: clipped to $[+180^\circ - \delta, +180^\circ]$.
     - West polygon: clipped to $[-180^\circ, -180^\circ + \delta]$.
   - Both polygons are rendered simultaneously with matching emerald styling.

---

## 4. Ground Track & Dynamic Footprint Presentation

```
                     Orbit Track (Direction Vector ===>)
                     ───────────────▲───────────────
                                    │
               Instantaneous        │
               Footprint Polygon    │ Sub-Satellite Point (SSP)
             ┌──────────────────────┼──────────────────────┐
             │                      ● (Sat Boresight)      │
             │                      │                      │
             └──────────────────────┴──────────────────────┘
                   ◄─────── Swath Width 14.7 km ───────►
```

### 4.1 Real-Time Playback Synchronization
During playback (or interactive scrubbing):
1. **Sub-Satellite Point**:
   - The yellow marker moves smoothly along the ground track.
   - An orienting arrow points in the instantaneous Earth-relative ground course direction.
2. **Current Footprint**:
   - The polygon coordinates are fetched directly from `MissionGeometrySolution.footprints[k]`.
   - During **FMC Slowdown (70%)**, the forward progression of the polygon along the track slows down visibly compared to the rapidly advancing sub-satellite marker!
   - During **FMC Ground Lock**, the polygon remains pinned to the locked ground point while the satellite flies over it!
3. **Off-Earth / Limb Crossing Indicator**:
   - If the optical line of sight misses the Earth limb ($\Delta < 0$), the footprint polygon is hidden and a dashed crosshair appears at the horizon intercept with an amber badge: `"Limb Grazing — No Ground Intercept"`.

---

## 5. Swath Corridor & Footprint Trail Accumulation

To visualize total mission coverage over an imaging pass, the 2D map supports **Footprint Trail Accumulation**:
- **Trail Buffer**: Accumulates the outer boundary envelope of footprints generated during the simulation pass.
- **Controls**:
  - `[✔] Show Swath Trail`: Toggles visibility of the accumulated coverage ribbon.
  - `Trail Mode`: Dropdown with options `[Active FMC Window Only]`, `[Past 30 Seconds]`, `[Full Mission Pass]`.
  - `[ 🗑 Clear Trail ]`: Flushes accumulated polygon history.
- **Rendering Optimization**: Footprint vertices are stored in a pre-allocated quad strip and rendered using a single `matplotlib.collections.PolyCollection` for maximum framerate.

---

## 6. Map Navigation Toolbar & Interactive Actions

Positioned directly above the 2D map canvas:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ [ ⊕ Fit Orbit ] [ ⊙ Fit Footprint ] [ 🌐 Global Map ] │ [✔] Swath Trail │ Lat: +38.4° Lon: -105.1°│
└────────────────────────────────────────────────────────────────────────────────────────┘
```

1. **`[ ⊕ Fit Orbit ]`**:
   Automatically calculates the bounding box of the entire propagated ground track $[\lambda_{\min}, \lambda_{\max}] \times [\phi_{\min}, \phi_{\max}]$ (with $10\%$ margin) and animates the viewport smoothly.
2. **`[ ⊙ Fit Footprint ]`**:
   Zooms into the local $200\text{ km} \times 200\text{ km}$ region centered on the current payload boresight intercept. Ideal for inspecting high-resolution ground dwell during FMC.
3. **`[ 🌐 Global Map ]`**:
   Resets view to full Earth extents ($[-180, +180] \times [-90, +90]$).
4. **Interactive Hover Coordinate Readout**:
   Moving the mouse over the canvas updates the status bar in real-time with cursor geodetic coordinates:
   `Cursor: 42°15'30"N, 71°04'20"W (Lat: +42.258°, Lon: -71.072°)`.

---

## 7. Future AOI (Area of Interest) Placeholder

Per product scope (Doc 01), user-defined target catalogs, polygons of interest (AOIs), and revisit statistics are **future capabilities (v5.0)**.
- To prevent user confusion, the 2D toolbar contains a subtle, disabled placeholder button:
  `[ ⚑ Target / AOI ]` with tooltip:
  > *"Target catalogs and Area of Interest (AOI) access analysis are scheduled for v5.0. STK Attitude Designer v4 focus is programmatic attitude and dynamic Forward Motion Compensation (FMC)."*
- No broken or half-implemented target tracking buttons are exposed.
