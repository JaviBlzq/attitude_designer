# v4 GUI redesign report

## 1. Problems found in the old GUI

The previous window exposed setup and analysis as competing tab sets inside a
three-pane splitter. Attitude programming, mission geometry, spacecraft setup,
plots, ADCS, the Ground Map and the 3D renderer were visible or hidden according
to two unrelated tab systems. The result did not reflect the operator workflow:
the user had to know which mode and tab contained a physical input, the 3D view
was a narrow auxiliary pane, and a full-width playback/status row carried too
many unrelated controls.

The hidden pages also contributed their size hints to the window. At smaller
desktop sizes this forced the top-level window wider than the requested geometry.
Forms and visualizations competed for width instead of allowing one principal
task to use the workspace.

## 2. Root cause of missing TLE UI

`OrbitPanel` already contained TLE fields, but it was nested under the second
left-side tab, **Mission Geometry**. Basic mode explicitly hid left tabs 1, 2 and
3, so a default Basic user could not reach the orbit source at all. There was no
dedicated Orbit destination and no explicit Validate action.

Orbit is now a first-class PROJECT / Orbit destination. TLE / SGP4 and Keplerian
are mutually exclusive presentations. TLE exposes Line 1, Line 2, Validate and
Load from file, followed by parsed NORAD ID, epoch, inclination, eccentricity,
RAAN, argument of perigee and mean motion. Invalid TLEs use restrained red text;
valid fields do not become a field of green controls.

## 3. Root cause of blank 2D map

The renderer required all three of `MissionSolution`, orbit and mission geometry
before it drew anything. If geometry was disabled, missing or partially
unavailable, it cleared the orbit artists too. The application disabled the map
whenever the state was not CURRENT, and no empty-state explanation existed.
Because geometry configuration was hidden in Basic mode and defaults off for
legacy compatibility, a blank or inert map was the normal first experience.

The map now renders the orbit whenever the canonical solution contains orbit
states, independently of footprint availability. It displays an explicit no
solution, footprint unavailable, or coastline-asset diagnostic as appropriate.
Packaged Natural Earth coastlines, split past/future ground track, current SSP,
course marker, current footprint and boresight intercept use the existing
MissionSolution arrays. Stale results remain inspectable while the state banner
and export policy continue to identify them as stale. Approved antimeridian
track interpolation and polygon clipping are unchanged.

## 4. Root cause of missing 3D view

The PyVista/VTK mission renderer and its Earth/orbit/frustum actors already
existed. Its primary integration defect was architectural: it lived in the third
pane of a setup/results splitter and Basic mode assigned it only a small width.
It was not a named analysis destination, and renderer failure/offscreen messages
were not exposed through a stable diagnostic contract. A user could therefore
interpret a collapsed, disabled or backend-failed auxiliary panel as a missing
view.

Mission 3D is now a dedicated analysis workspace. The camera choices are in one
compact selector while the six compatibility buttons remain non-displayed API
handles. Backend failure has a named diagnostic panel and captured
`render_error`. Static Earth, grid, coastline and orbit actors are created on
solution publication; dynamic satellite transforms, frustum points, footprint
points and vectors continue to update in place. No Cesium or network dependency
was introduced.

## 5. New navigation architecture

The main shell is a two-pane splitter: a compact section tree and one focused
workspace.

```text
PROJECT       Mission, Orbit
SPACECRAFT    Properties, Attitude, Reaction Wheels, Sensor
OPERATIONS    Timeline, FMC
ANALYSIS      Overview, Plots, Ground Map, Mission 3D, ADCS
OUTPUT        Export
```

Properties and Reaction Wheels route to the appropriate existing ADCS subpage;
Timeline and Attitude share the one existing chronology/editor. These are routes,
not duplicate widgets or state. The top toolbar contains only New, Open, Save,
Calculate and Export. Conventional File, View, Analysis and Help menus retain the
less frequent commands.

## 6. Basic and Advanced behavior

Both modes operate on the same `Project` and the same editor instances. Switching
mode never copies, reloads or solves the project. Basic retains mission, orbit,
spacecraft, attitude, sensor, timeline, FMC and primary analysis. It hides sensor
mounting details, the FMC interval/constraint group, advanced mission/STK fields,
reaction-wheel detail navigation and the full ADCS analysis entry. Advanced
reveals those controls plus existing detailed plot/table columns. The single
project boresight combo was physically moved into Sensor rather than duplicated.

## 7. Responsive strategy

- A horizontal splitter allocates a bounded 132–230 px navigation rail and a
  stretching workspace.
- Configuration pages use vertically resizable scroll areas with a bounded form
  width; visualization pages directly own the expanding canvas.
- A custom stack reports a sane minimum size instead of allowing large hidden
  ADCS pages to force the main window wider than the requested desktop size.
- The navigation rail compacts below 1500 px. Secondary UTC telemetry hides below
  1180 px and Loop hides below 1050 px.
- Attitude uses a vertical splitter for chronology/editor/results. Both splitter
  states and window geometry are persisted; Reset Layout restores useful defaults.
- Automated smoke sizes are 1366x768, 1600x900 and 1920x1080.

## 8. 2D implementation

The Ground Map remains an offline Matplotlib renderer. Coastline geometry is
loaded once. Track and footprint artists consume only published arrays and cursor
index. Basic mode exposes Fit Orbit, Fit Footprint and Global Map. Trail/AOI
controls are progressive Advanced controls. The map is never placed in a scroll
area, and redraw uses the existing `draw_idle`/offscreen-safe path.

## 9. 3D implementation

The native PyVistaQt/VTK stack remains unchanged scientifically. Default mission
layers are Earth, orbit, satellite, frustum and footprint; body, VVLH and wheel
axes remain opt-in. The WGS84 actor is oblate and uses the same WGS84 constants as
the engine. Rectangular/conical frustum boundaries terminate at the computed
footprint. Camera and layer interactions remain display-only.

## 10. MissionSolution boundary

The calculation worker still calls only:

```text
Project snapshot -> solve_mission() -> MissionSolution
                 -> MissionPresentationModel -> widgets
```

No GUI module gained propagation, WGS84, sensor, FMC, ADCS, wheel-allocation or
footprint equations. Overview, map and 3D consume published values. The same
mission index drives the 2D footprint, 3D footprint and spacecraft position.

## 11. State-machine integration

`NO_SOLUTION`, `CALCULATING`, `CURRENT`, `STALE` and `ERROR` remain authoritative.
Physical edits increment the project revision and invalidate export immediately.
The existing safe debounce still calculates a copied project and rejects stale
worker results; F5/Ctrl+R and the Calculate toolbar action provide explicit
recalculation. Navigation, camera, layer, fit and playback operations do not
change the project or solve request. The bottom status strip carries state and
MET/UTC telemetry; the analysis-only playback bar owns the single cursor.

## 12. Performance observations

The redesign removes simultaneous layout of the large configuration, plot and 3D
panes. Map coastlines and VTK static actors remain cached. Cursor updates mutate
existing Matplotlib collections, VTK transforms and preallocated PolyData rather
than rebuilding the scene. No performance benchmark or physical-GPU frame-rate
claim is made from the offscreen environment.

## 13. Automated tests

New GUI tests cover:

- all 14 primary navigation destinations;
- TLE/Kepler visibility and parsed TLE metadata;
- 1366x768, 1600x900 and 1920x1080 non-zero visualization sizes;
- Basic/Advanced shared editor state;
- map and 3D explanatory empty/failure states;
- navigation, camera, map and shared-cursor actions not recalculating.

Existing tests continue to cover MissionSolution publication, unified cursor
indices, coastlines, track/footprint artists, antimeridian splitting, VTK actor
transforms, solution-state transitions and legacy project behavior.

## 14. Manual workflows

Offscreen captures were inspected at 1366x768 (Orbit) and 1920x1080 (Ground Map).
The Orbit form remains contained and readable; the Ground Map expands to the
workspace and visibly contains coastlines, SSP/course, track and footprint. The
offscreen platform intentionally shows the explicit 3D diagnostic because it has
no native OpenGL context. Physical-display GPU rendering, continuous drag resize,
125/150% subjective text quality and native input-device interaction remain an
operator validation activity; no visual PASS is fabricated for those items.

## 15. Remaining limitations

- Native OpenGL/VTK appearance and camera interaction still require a physical
  display/GPU audit.
- Headless screenshot font fallback can render missing glyph boxes; this is an
  environment font issue and should be checked on the deployment Windows image.
- Mission geometry remains opt-in for legacy compatibility. The Mission page now
  exposes the control, but old projects are not silently mutated.
- Target/AOI access remains future scope, as indicated by the disabled control.
- Scientific fidelity limitations recorded in the phase reports are unchanged.

No merge, release or tag was performed.
