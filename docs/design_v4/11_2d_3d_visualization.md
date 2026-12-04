# 11 — 2D Ground Track & 3D Mission Visualization

## 1. Overview & Architectural Role

`STK Attitude Designer v4.0` expands its visualization engine from a standalone satellite body view into a dual-view space mission environment:
1. **3D Interactive Space View (PyVista / VTK)**:
   - WGS84 textured/shaded Earth globe.
   - 3D orbital trajectory in Earth-Centered Earth-Fixed (ECEF) or TEME frame.
   - Satellite 3D model with true dynamic attitude orientation.
   - Translucent optical sensor frustum (pyramid or cone) piercing down from satellite to surface.
   - Projected 3D ground footprint on the ellipsoidal Earth surface.
   - Camera modes: Satellite-Following, Earth-Centered, and Footprint-Tracking.
2. **2D Geographic Ground Track & Coverage Map (Matplotlib)**:
   - Equirectangular projection ($\text{Longitude } [-180^\circ, +180^\circ]$, $\text{Latitude } [-90^\circ, +90^\circ]$).
   - Offline high-performance coastline and national boundary basemap (embedded, zero network dependency).
   - Continuous ground track of the Sub-Satellite Point (SSP).
   - Instantaneous sensor footprint polygon and accumulated swath coverage corridor.
   - Robust antimeridian / International Date Line (IDL, $\pm 180^\circ$) crossing and splitting algorithm.
3. **Synchronized Playback Architecture**:
   - Single global simulation clock driving 3D scene, 2D map, attitude plots, and ADCS telemetry in real-time or scrubbed playback.

---

## 2. 3D Interactive Space View (PyVista)

The application leverages `pyvistaqt.BackgroundPlotter` or `QtInteractor`, integrated seamlessly into the PySide6 UI.

```
                  [ Satellite at r_sat(t) ]
                            /|\
                           / | \
                          /  |  \
                         /   |   \  Optical Frustum (Translucent Cyan)
                        /    |    \
                       /     |     \
                      /      ▼      \
    ═════════════════[ Ground Footprint ]════════════════ Earth Surface (WGS84)
                            SSP
```

### 2.1 Visual Scene Elements
1. **WGS84 Earth Globe**:
   - Parametric ellipsoid mesh generated with semi-major axis $a = 6378.137\text{ km}$ and semi-minor axis $b = 6356.752\text{ km}$.
   - High-resolution NASA Blue Marble / Natural Earth day texture mapped via spherical UV coordinates.
   - Optional day/night terminator shading based on solar ephemeris vector.
2. **Orbital Trajectory**:
   - Complete orbit arc rendered as a 3D spline.
   - Dual-color encoding: past path rendered in solid cyan, future path in semi-transparent dashed/dimmed cyan.
   - Tick markers placed at user-defined intervals (e.g. every 10 minutes or at orbital nodes).
3. **Satellite Body & Attitude**:
   - Detailed satellite 3D model (or structural box with solar panels, antennas, and thrusters).
   - Scaled appropriately for visibility at mission scale, or rendered in a dual-viewport inset.
   - Positioned at $\mathbf{r}_{\text{sat}}(t)$ and oriented via transformation matrix $\mathbf{R}_{\text{sensor}\to\text{ECEF}}(t)$.
4. **Sensor Optical Frustum**:
   - Constructed dynamically from the satellite origin $\mathbf{s}_{\text{ECEF}}(t)$ to the surface intercept points $\mathbf{p}_{\text{ground}, i}(t)$.
   - For rectangular FOV: 4 boundary rays form a 4-sided pyramid with semi-transparent fill (opacity $\alpha = 0.25$).
   - For conical FOV: $N$ boundary rays form a 3D cone.
   - Boresight ray drawn as a solid central line in high-contrast yellow.
   - When rays miss Earth (limb crossing), frustum rays project to a fixed horizon distance ($2000\text{ km}$) and color shifts from cyan to warning orange.
5. **Ground Footprint Surface Patch**:
   - Triangulated polygon conforming to the curved WGS84 ellipsoid surface.
   - Visual outline drawn in bright green (`#00FF66`).

### 2.2 Camera Modes
- **Satellite Chase Mode**: Camera positioned behind and slightly above the satellite, maintaining fixed relative offset in VVLH frame. Shows spacecraft maneuvers and ground passing underneath.
- **Earth Centered / Global View**: Camera positioned in deep space looking at Earth center. Ideal for viewing full orbit revolutions and ground track geometry.
- **Sensor Boresight / Pilot View**: Camera positioned at satellite payload looking directly along optical boresight toward Earth. Shows exact payload framing scene.

---

## 3. 2D Geographic Ground Track & Coverage Map

The 2D map provides an immediate overview of global coverage, swath accumulation, and ground track progression.

```
 Lat
 +90 ┌─────────────────────────────────────────────────────────────┐
     │                                                             │
     │      SSP Track ───►  /                                      │
     │                     /   [Footprint]                         │
   0 │                    /    ┌───────┐                           │
     │                   /     │       │ Swath Corridor            │
     │                  /      └───────┘                           │
 -90 └─────────────────────────────────────────────────────────────┘
    -180                                                       +180 Lon
```

### 2.1 Offline Basemap Engine
To guarantee $100\%$ offline operation and avoid heavyweight GIS dependencies like `cartopy` or external WMS tile servers:
- The application bundles a compact, optimized vector coastline dataset (Natural Earth 1:110m low-res for instant loading, and 1:50m medium-res for detailed zoom) stored as binary NumPy arrays or compact GeoJSON.
- Rendered using standard `matplotlib.collections.LineCollection` with custom anti-aliased dark/light theme styling:
  - Land fill: `#1e2430`
  - Ocean background: `#0f131a`
  - Coastlines / borders: `#3a4659`

### 2.2 Antimeridian ($\pm 180^\circ$) Crossing & Splitting Algorithm
When the satellite ground track or sensor footprint crosses the International Date Line ($\lambda = \pm 180^\circ$), raw longitude points jump from $+179.9^\circ$ to $-179.9^\circ$ (a jump of $\approx 360^\circ$). Plotting these points directly produces unsightly horizontal streaks across the entire map canvas.

#### Line Splitting Algorithm (Ground Track):
```python
def split_ground_track_at_dateline(lats: np.ndarray, lons: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
    """Split ground track line segments crossing the +/- 180 degree meridian."""
    segments = []
    curr_lats = [lats[0]]
    curr_lons = [lons[0]]
    
    for i in range(1, len(lons)):
        dlon = lons[i] - lons[i-1]
        
        # Check for dateline jump
        if abs(dlon) > 180.0:
            # Interpolate latitude at crossing
            sign = 1.0 if dlon < 0 else -1.0
            lon_boundary = sign * 180.0
            fraction = (lon_boundary - lons[i-1]) / (lons[i] - sign * 360.0 - lons[i-1])
            lat_cross = lats[i-1] + fraction * (lats[i] - lats[i-1])
            
            curr_lats.append(lat_cross)
            curr_lons.append(lon_boundary)
            segments.append((np.array(curr_lats), np.array(curr_lons)))
            
            # Start new segment on the opposite side
            curr_lats = [lat_cross, lats[i]]
            curr_lons = [-lon_boundary, lons[i]]
        else:
            curr_lats.append(lats[i])
            curr_lons.append(lons[i])
            
    segments.append((np.array(curr_lats), np.array(curr_lons)))
    return segments
```

#### Polygon Splitting Algorithm (Footprints & Swaths):
For a footprint polygon whose vertices span across $\lambda = \pm 180^\circ$:
1. Check if $\max(\lambda_i) - \min(\lambda_i) > 180^\circ$.
2. If true, split the polygon along the $\lambda = \pm 180^\circ$ meridian into two separate planar polygons (Eastern hemisphere patch and Western hemisphere patch).
3. Render both patches using `matplotlib.patches.Polygon`.

---

## 4. Swath Corridor Accumulation

As the satellite propagates through the FMC and imaging pass:
1. At each time step $t_k$, the instantaneous footprint polygon vertices are recorded.
2. The union envelope of consecutive footprint polygons forms the **Accumulated Swath Corridor**.
3. To maintain high interactive rendering performance (60 FPS):
   - Only keyframe footprints (sampled every $\Delta t_{\text{swath}} \approx 0.5\text{ s}$) are added to the cumulative swath buffer.
   - Left-edge points and right-edge points are connected into a quad-strip ribbon.
   - User can toggle between:
     - `Instantaneous Footprint Only` (shows single current footprint box).
     - `Swath Envelope` (shows full accumulated corridor).
     - `Both`.

---

## 5. Synchronized Timeline & Playback Controller

A central simulation clock governs all visualization components:

```
                      ┌────────────────────────────┐
                      │    Playback Controller     │
                      │  (Play / Pause / Scrub /   │
                      │   1x, 2x, 5x, 10x, 50x)    │
                      └─────────────┬──────────────┘
                                    │
         ┌──────────────────────────┼──────────────────────────┐
         │                          │                          │
         ▼                          ▼                          ▼
┌──────────────────┐      ┌──────────────────┐      ┌──────────────────┐
│  3D PyVista View │      │  2D Ground Map   │      │ Dynamic ADCS     │
│ (Globe, Frustum) │      │ (Track, Footpr.) │      │ Telemetry Plots  │
└──────────────────┘      └──────────────────┘      └──────────────────┘
```

### 5.1 Playback Features
- **Time Slider & Scrubber**: Dragging the slider instantly updates the 3D orbit position, satellite attitude, sensor frustum, 2D map marker, and plot cursor lines.
- **Speed Multipliers**: Real-time ($1\times$), $2\times$, $5\times$, $10\times$, $25\times$, $50\times$, and $100\times$.
- **Keyframe Stepping**: Jump directly to `FMC Start`, `FMC Peak Slowdown`, `FMC Exit`, or maximum wheel torque events.
- **Frame Rate Throttling**: Updates are throttled using a `QTimer` operating at $30\text{ Hz}$ or $60\text{ Hz}$ to avoid lagging the UI thread during high-speed replay.

---

## 6. Python Interfaces & Component Structure

```python
# src/attitude_designer/gui/widgets/map_2d_widget.py
from PySide6.QtWidgets import QWidget, QVBoxLayout
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
import numpy as np

class GroundTrackMapWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.figure = Figure(figsize=(8, 4), facecolor="#0f131a")
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.ax = self.figure.add_subplot(111, facecolor="#0f131a")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.canvas)
        
        self._init_basemap()
        
    def _init_basemap(self):
        """Draw offline coastlines and lat/lon grid."""
        self.ax.set_xlim(-180, 180)
        self.ax.set_ylim(-90, 90)
        self.ax.set_xlabel("Longitude (deg)", color="#8b949e")
        self.ax.set_ylabel("Latitude (deg)", color="#8b949e")
        self.ax.tick_params(colors="#8b949e")
        self.ax.grid(True, color="#21262d", linestyle="--", alpha=0.5)
        
    def update_state(
        self,
        ssp_lat: float,
        ssp_lon: float,
        footprint_lats: np.ndarray,
        footprint_lons: np.ndarray,
        track_segments: list[tuple[np.ndarray, np.ndarray]],
    ):
        """Update satellite marker, ground track, and footprint polygon."""
        # Clears dynamic elements and redraws without rebuilding basemap
        pass
```

---

## 7. Performance & Verification Benchmarks

| Feature | Condition | Target Metric | Acceptance Criteria |
|:---|:---|:---|:---|
| **2D Map Rendering** | Active continuous ground track + 100 footprint vertices | Frame rendering latency | $< 16\text{ ms}$ ($\ge 60\text{ FPS}$) |
| **3D Frustum Update** | Dynamic 3D cone with 32 boundary rays intersecting WGS84 | Per-step compute & render | $< 25\text{ ms}$ ($\ge 40\text{ FPS}$) |
| **Dateline Crossing** | Ground track crossing at $(\text{lat}=10^\circ, \text{lon}=\pm 180^\circ)$ | Zero horizontal canvas streak | Visual verification + unit test |
| **Basemap Dependency** | Completely offline execution (airplane mode) | Zero network calls | No HTTP requests or socket binds |
| **Scrubber Responsiveness**| Interactive scrub across 1000-point timeline | Instant visual update | No UI freeze or queue backlog |

