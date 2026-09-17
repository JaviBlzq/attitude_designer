"""Central, maintainable parameter-help metadata and Qt wiring.

The long-form source is ``docs/ux_ui_parameter_help_catalog.md``.  This module
contains the concise runtime copy only; widgets reference stable field IDs so
the UI does not scatter scientific definitions across panels.
"""

from __future__ import annotations

import json
import re
import typing
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from PySide6.QtWidgets import QCheckBox, QFormLayout, QLabel, QTableWidget, QWidget

from ..resources import resource_path


@dataclass(frozen=True)
class ParameterHelp:
    field_id: str
    label: str
    short: str
    aliases: tuple[str, ...] = ()


_DATA = (
    (
        "PR01",
        "Project name",
        "Identifies this design in project and suggested export names; it does not change attitude.",
    ),
    (
        "PR02",
        "Scenario epoch (UTC)",
        "UTC date and time corresponding to program t = 0. It must match the STK scenario epoch.",
    ),
    (
        "PR03",
        "Duration [s]",
        "Analysis horizon measured from t = 0. Segments beyond it are clipped and reported.",
    ),
    (
        "PR04",
        "Calculation dt [s]",
        "Nominal spacing of scientific samples [s]. Exact maneuver boundaries may add extra samples.",
    ),
    (
        "PR05",
        "Central body",
        "Central body declared for reference and export. This field does not add orbit propagation.",
    ),
    (
        "PR06",
        "Reference frame",
        "Frame in which attitude is interpreted and exported. VVLH depends on the importing object's trajectory.",
    ),
    (
        "PR07",
        "YPR sequence",
        "Euler convention used by this version: STK 321. Euler rates are not body p/q/r for combined motion.",
    ),
    (
        "PR08",
        "Preview FPS",
        "Viewer updates per second. This affects playback only, not scientific sampling or physical rate.",
    ),
    (
        "EX01",
        "CoordinateAxes override",
        "STK CoordinateAxes text for VVLH or Custom frames. Must be a valid single line; does not override J2000/ICRF/Fixed.",
    ),
    (
        "EX02",
        "Interpolation",
        "Interpolation method written to the STK attitude file; current files use Lagrange.",
    ),
    (
        "EX03",
        "Order",
        "Lagrange interpolation order written to STK [1–20]. It does not resample the calculated trajectory.",
    ),
    (
        "EX04",
        "Format",
        "STK attitude representation. This version exports scalar-last time quaternions.",
    ),
    (
        "PR09",
        "Payload boresight",
        "Optical direction in body axes. It is used by the preliminary pointing-deviation model.",
    ),
    (
        "SG01",
        "Name",
        "Stable human-readable segment name used by the timeline, plots and validation messages.",
    ),
    (
        "SC01",
        "Axis",
        "Euler channel commanded by this scan: Roll, Pitch or Yaw in the project convention.",
    ),
    ("SC02", "Range Min", "Minimum commanded scan angle [deg]. It must be lower than the maximum."),
    (
        "SC03",
        "Range Max",
        "Maximum commanded scan angle [deg]. Excursion is maximum minus minimum.",
    ),
    (
        "SG05",
        "Start Time",
        "Absolute segment start measured from scenario t = 0 [s]. Touching segment boundaries are allowed.",
    ),
    (
        "SC05",
        "Repeat Mode",
        "Choose whether the scan fills the remaining simulation, runs a cycle count, or uses a duration.",
    ),
    ("SC06", "Cycles", "Number of full scan periods. Fractional values end on a partial cycle."),
    (
        "SG06",
        "Duration",
        "Time occupied by this segment [s]. The resolved end is shown in the timeline.",
    ),
    (
        "SC04",
        "Kinematic Shape",
        "Temporal shape of a periodic scan. Ideal profiles can contain non-physical derivative jumps.",
    ),
    (
        "SC07",
        "Define By",
        "Select the primary timing input: period, angular rate, or kinematic constraints.",
    ),
    (
        "SC09",
        "Period",
        "Time for a complete min-to-max-to-min cycle [s], including configured endpoint dwells.",
    ),
    (
        "SC08",
        "Angular Rate",
        "Scan speed input [deg/s]. Depending on profile it is constant, a peak, or a constraint.",
    ),
    (
        "SC10",
        "Max Accel",
        "Maximum local angular acceleration used by compatible profiles [deg/s²].",
    ),
    (
        "SC11",
        "Max Jerk",
        "Maximum rate of change of angular acceleration used by S-Curve [deg/s³].",
    ),
    (
        "SC12",
        "Dwell at Min",
        "Time held at the minimum scan angle on each visit [s]; this is not a program-level Hold.",
    ),
    (
        "SC13",
        "Dwell at Max",
        "Time held at the maximum scan angle on each visit [s]; included in the scan period.",
    ),
    (
        "SC14",
        "Initial Position",
        "Position where this scan begins: minimum, center, maximum or a custom angle.",
    ),
    (
        "SC15",
        "Custom Start",
        "Initial scan angle [deg]. It must lie inside the scan range and match an incoming program boundary.",
    ),
    (
        "SC16",
        "Initial Direction",
        "Direction of the first scan leg. It also defines how a resumed pattern leaves its boundary.",
    ),
    (
        "SL02",
        "Target Roll",
        "Absolute Roll target [deg] at the end of the Slew when Roll is active.",
    ),
    (
        "SL03",
        "Target Pitch",
        "Absolute Pitch target [deg] at the end of the Slew when Pitch is active.",
    ),
    ("SL04", "Target Yaw", "Absolute Yaw target [deg] at the end of the Slew when Yaw is active."),
    (
        "SL01",
        "Active Axes",
        "Euler channels owned by this Slew. Other channels retain the current program state.",
    ),
    (
        "SL05",
        "Profile Shape",
        "Motion profile connecting incoming attitude to the selected targets.",
    ),
    (
        "SL06",
        "Timing Mode",
        "Use a requested duration or let active constraints determine the Slew duration.",
    ),
    (
        "SL08",
        "Max Rate",
        "Local slew/scan rate limit [deg/s], distinct from the spacecraft body-rate norm.",
    ),
    (
        "HO02",
        "Attitude source",
        "Incoming attitude pauses the current state. Explicit attitude must match the boundary or use a preceding Slew.",
    ),
    (
        "HO03",
        "Roll",
        "Explicit Roll held during this segment [deg]. Disabled when incoming attitude is used.",
    ),
    (
        "HO04",
        "Pitch",
        "Explicit Pitch held during this segment [deg]. Disabled when incoming attitude is used.",
    ),
    (
        "HO05",
        "Yaw",
        "Explicit Yaw held during this segment [deg]. Disabled when incoming attitude is used.",
    ),
    (
        "CU01",
        "CSV Path",
        "CSV source with strictly increasing time_s and supported angle columns in degrees.",
    ),
    (
        "LI01",
        "|Roll| [deg]",
        "Maximum permitted absolute Roll angle [deg]. This validates; it does not reshape the profile.",
    ),
    ("LI02", "|Pitch| [deg]", "Maximum permitted absolute Pitch angle [deg]."),
    ("LI03", "|Yaw| [deg]", "Maximum permitted absolute Yaw angle [deg]."),
    (
        "LI04",
        "|Body rate| [deg/s]",
        "Limit on physical body-rate norm ‖ω‖ [deg/s], not on each Euler derivative.",
    ),
    ("LI05", "|Body accel| [deg/s²]", "Limit on physical angular-acceleration norm ‖α‖ [deg/s²]."),
    (
        "LI06",
        "|Body jerk| [deg/s³]",
        "Limit on the calculated physical jerk norm [deg/s³]; sampling can affect peaks.",
    ),
    (
        "IN01",
        "Spacecraft Mass",
        "Total spacecraft mass [kg] used by geometry-based inertia. Manual inertia is not silently scaled.",
    ),
    (
        "IN02",
        "Inertia Mode",
        "Manual uses the entered tensor; Estimate From Geometry uses the current mass, bus and solar-wing model.",
    ),
    (
        "IN03",
        "Bus Dimensions",
        "Rigid bus dimensions Lx/Ly/Lz [m] in body axes, used by geometry and estimated inertia.",
    ),
    (
        "IN06",
        "Solar Wings (±Y)",
        "Dimensions [m] and total mass fraction of the two symmetric solar wings.",
    ),
    (
        "IN10",
        "Payload Aperture",
        "Payload aperture diameter [m]; display geometry only, not optical performance or a separately modeled payload mass.",
    ),
    (
        "IN12",
        "Payload geometry axis",
        "Direction of payload display geometry in body axes. It is preserved independently of tab changes.",
    ),
    (
        "IN13",
        "Ixx",
        "Spacecraft inertia about body X [kg·m²], used directly when Manual inertia is active.",
    ),
    (
        "IN14",
        "Iyy",
        "Spacecraft inertia about body Y [kg·m²]. The complete tensor must be positive definite.",
    ),
    ("IN15", "Izz", "Spacecraft inertia about body Z [kg·m²]."),
    ("IN16", "Ixy", "Symmetric XY cross term of the inertia tensor [kg·m²], including its sign."),
    ("IN17", "Ixz", "Symmetric XZ cross term of the inertia tensor [kg·m²], including its sign."),
    ("IN18", "Iyz", "Symmetric YZ cross term of the inertia tensor [kg·m²], including its sign."),
    (
        "RW01",
        "Reaction wheel name",
        "Stable reaction-wheel name used in allocation results, plots and validation messages.",
    ),
    (
        "RW02",
        "Axis X",
        "X component of the wheel's positive spin axis in body coordinates; normalized with Y and Z.",
    ),
    (
        "RW03",
        "Axis Y",
        "Y component of the wheel's positive spin axis in body coordinates; the vector must be non-zero.",
    ),
    ("RW04", "Axis Z", "Z component of the wheel's positive spin axis in body coordinates."),
    (
        "RW05",
        "Max Torque [N·m]",
        "Nominal wheel torque magnitude [N·m], before the configured derating factor.",
    ),
    (
        "RW06",
        "Max Momentum [N·m·s]",
        "Maximum stored wheel momentum [N·m·s] used by saturation checks.",
    ),
    (
        "RW07",
        "Max Speed [rpm]",
        "Maximum rotor speed magnitude [rpm]. Speed is related to momentum through rotor inertia.",
    ),
    (
        "RW08",
        "Wheel Inertia [kg·m²]",
        "Rotor inertia about its spin axis [kg·m²]; this is not spacecraft inertia.",
    ),
    (
        "RW09",
        "Initial Speed [rpm]",
        "Signed rotor speed at scenario t = 0 [rpm], referenced to the configured positive axis.",
    ),
    (
        "RW10",
        "Enabled",
        "Includes this wheel in torque allocation. Disable it to study loss of that actuator.",
    ),
    (
        "RW11",
        "Torque Derating",
        "Dimensionless multiplier applied to nominal wheel torque capability; 1 means nominal.",
    ),
    (
        "RW12",
        "Allocation Weight",
        "Positive relative penalty used by weighted torque allocation; larger tends to reduce use.",
    ),
    ("RW13", "Idle Power [W]", "Constant preliminary electrical load for this enabled wheel [W]."),
    (
        "RW14",
        "Speed Power [W/rpm]",
        "Linear preliminary power coefficient per absolute wheel speed [W/rpm].",
    ),
    (
        "RW15",
        "Torque Power [W/N·m]",
        "Linear preliminary power coefficient per absolute allocated torque [W/(N·m)].",
    ),
    (
        "DY08",
        "Period [s]",
        "Period of the configured sinusoidal disturbance torque [s], not the scan or orbit period.",
    ),
    (
        "DY09",
        "Phase [deg]",
        "Initial phase of sinusoidal disturbance torque [deg] at scenario t = 0.",
    ),
    (
        "DS02",
        "Threshold [fraction]",
        "Wheel-momentum fraction that starts the preliminary external unload model.",
    ),
    (
        "DS03",
        "Target [fraction]",
        "Momentum fraction targeted by an unload action; it must be below the trigger threshold.",
    ),
    ("DS04", "Unload rate [N·m·s/s]", "Magnitude of preliminary momentum removal rate [N·m·s/s]."),
    ("DS05", "Unload duration [s]", "Maximum duration of one momentum-unload interval [s]."),
    ("DS06", "Cooldown [s]", "Minimum delay after an unload before another may begin [s]."),
    (
        "LI07",
        "Low-margin threshold",
        "Remaining actuator-margin fraction below which the UI reports a warning.",
    ),
    (
        "SE01",
        "Mode",
        "Settling criterion: fixed post-event delay or threshold-based stability, according to the selected model.",
    ),
    (
        "SE02",
        "Fixed time [s]",
        "Fixed non-usable time after supported events [s]. Effective only in fixed-time settling mode.",
    ),
    (
        "SE03",
        "Rate threshold [deg/s]",
        "Body-rate threshold used by threshold-based settling [deg/s].",
    ),
    (
        "SE04",
        "Acceleration threshold [deg/s²]",
        "Body-acceleration threshold used by threshold-based settling [deg/s²].",
    ),
    (
        "SE05",
        "Stable window [s]",
        "Continuous time that thresholds must remain satisfied before stable state is declared [s].",
    ),
    (
        "PL02",
        "Max off-nadir [deg]",
        "Maximum permitted deviation from nominal payload pointing [deg]; no orbit geometry is propagated.",
    ),
    (
        "PL03",
        "Max body rate [deg/s]",
        "Maximum physical body-rate norm allowed while payload is usable [deg/s].",
    ),
    (
        "PL04",
        "Max body accel [deg/s²]",
        "Maximum physical angular-acceleration norm for payload usability [deg/s²].",
    ),
    (
        "PL05",
        "Max jitter [arcsec]",
        "Maximum preliminary jitter proxy allowed for payload usability [arcsec].",
    ),
    (
        "PL06",
        "Minimum stable duration [s]",
        "Minimum length of a stable interval before it counts as a usable payload window [s].",
    ),
    (
        "PL07",
        "Exposure time [s]",
        "Required uninterrupted exposure duration [s] used to identify valid start instants.",
    ),
    ("PL08", "Exposure max rate [deg/s]", "Body-rate limit throughout an exposure [deg/s]."),
    (
        "PL09",
        "Exposure max accel [deg/s²]",
        "Body-acceleration limit throughout an exposure [deg/s²].",
    ),
    (
        "PO01",
        "Star tracker",
        "Star-tracker contribution to the preliminary pointing knowledge budget [arcsec].",
    ),
    (
        "PO02",
        "Gyro",
        "Gyroscope contribution to the preliminary pointing knowledge budget [arcsec].",
    ),
    (
        "PO03",
        "Control",
        "Pointing-control contribution to the preliminary control-error budget [arcsec].",
    ),
    ("PO04", "Alignment", "Alignment/calibration contribution combined by RSS [arcsec]."),
    ("PO05", "Thermoelastic", "Thermoelastic alignment contribution combined by RSS [arcsec]."),
    (
        "PO06",
        "Jitter RMS",
        "User-entered RMS jitter contribution [arcsec]; declare the assumed statistical convention.",
    ),
    (
        "JI02",
        "Proxy base",
        "Baseline preliminary jitter proxy [arcsec], present even at zero wheel demand.",
    ),
    ("JI03", "Speed coefficient", "Jitter added at full normalized wheel-speed usage [arcsec]."),
    ("JI04", "Torque coefficient", "Jitter added at full normalized wheel-torque usage [arcsec]."),
    (
        "PW02",
        "Base spacecraft [W]",
        "Constant non-payload spacecraft load in the preliminary power model [W].",
    ),
    ("PW03", "Payload off [W]", "Payload electrical load in its off state [W]."),
    ("PW04", "Payload standby [W]", "Payload electrical load while available but not imaging [W]."),
    (
        "PW05",
        "Payload imaging [W]",
        "Payload electrical load during modeled imaging intervals [W].",
    ),
    (
        "MC01",
        "Runs",
        "Number of deterministic Monte Carlo samples. More runs improve sampling but take longer.",
    ),
    ("MC02", "Seed", "Random seed used to reproduce the same Monte Carlo draws."),
    (
        "OP01",
        "Objective",
        "Quantity optimized for an eligible maneuver. The result remains tied to the source project revision.",
    ),
    (
        "PR10",
        "Analysis Fidelity",
        "Calculation scope: Kinematics, or Kinematics plus preliminary ADCS loads, wheels, payload and power.",
    ),
    (
        "DY01",
        "Enable bias + sinusoidal load",
        "Adds the configured constant and sinusoidal disturbance torques; it does not estimate an orbital environment.",
    ),
    (
        "DS01",
        "Enable external unloading",
        "Enables the preliminary external momentum-unload model with threshold, target and cooldown.",
    ),
    (
        "LI08",
        "Actuator exceedance blocks STK export",
        "When enabled, reaction-wheel limit errors make the current result non-exportable.",
    ),
    (
        "IN21",
        "Advanced off-diagonal products of inertia",
        "Shows the XY/XZ/YZ cross terms of the manual inertia tensor; hiding them preserves their values.",
    ),
    (
        "PL01",
        "Enable payload constraints",
        "Evaluates configured payload usability, exposure and pointing constraints; disabling it yields no payload assessment.",
    ),
    (
        "PL10",
        "Require dwell before usable",
        "Requires the modeled dwell/stability condition before an interval is counted as payload-usable.",
    ),
    (
        "JI01",
        "User-defined preliminary jitter proxy",
        "Adds the configured baseline and wheel-usage terms; this is not a structural dynamics simulation.",
    ),
    (
        "PW01",
        "Enable power proxy",
        "Calculates a preliminary electrical-load timeline; disabled means not evaluated, not zero consumption.",
    ),
    (
        "RW18",
        "Custom Sizing Margin",
        "Percentage added to calculated peak demand for a sizing suggestion; it does not change wheel capability.",
    ),
    (
        "VI08",
        "Roll / p / X",
        "Shows the Roll angle, body p rate, or body-X derivative for the currently selected plot quantity; these are not generally equivalent.",
    ),
    (
        "VI09",
        "Pitch / q / Y",
        "Shows the Pitch angle, body q rate, or body-Y derivative for the selected quantity.",
    ),
    (
        "VI10",
        "Yaw / r / Z",
        "Shows the Yaw angle, body r rate, or body-Z derivative for the selected quantity.",
    ),
    (
        "MC06",
        "Ixx",
        "Relative uncertainty [%] on effective Ixx [kg m²], manual or geometry-derived. Normal: relative standard deviation; uniform: half-width; fixed: unchanged.",
    ),
    (
        "MC07",
        "Iyy",
        "Relative uncertainty [%] on effective Iyy [kg m²]. Normal: relative standard deviation; uniform: half-width; fixed: unchanged.",
    ),
    (
        "MC08",
        "Izz",
        "Relative uncertainty [%] on effective Izz [kg m²]. Normal: relative standard deviation; uniform: half-width; fixed: unchanged.",
    ),
    (
        "MC09",
        "Initial Wheel Speed",
        "Relative uncertainty [%] in initial wheel RPM; independent factor per wheel. Zero stays zero. Normal spread is sigma; uniform spread is half-width.",
    ),
    (
        "MC10",
        "Wheel Torque Capability",
        "Relative uncertainty [%] in each wheel torque capability [N m]. Normal spread is sigma; uniform spread is half-width.",
    ),
    (
        "MC11",
        "Wheel Inertia",
        "Relative uncertainty [%] in each rotor inertia [kg m²], affecting RPM to momentum conversion. Normal spread is sigma; uniform spread is half-width.",
    ),
    (
        "MC12",
        "Disturbance Torque",
        "Relative uncertainty [%]: common factor on disturbance bias and sinusoidal amplitude; no effect when disabled. Normal spread is sigma; uniform spread is half-width.",
    ),
    (
        "MC13",
        "Settling Threshold",
        "Relative uncertainty [%] on rate and acceleration thresholds; no effect in fixed-time mode. Normal spread is sigma; uniform spread is half-width.",
    ),
    (
        "MC14",
        "Pointing Error Terms",
        "Relative uncertainty [%] on RSS budget terms [arcsec], not time-dependent wheel jitter. Normal spread is sigma; uniform spread is half-width.",
    ),
    (
        "ORB01",
        "Orbit Source",
        "Selects SGP4 propagation from TLE or analytical two-body Keplerian propagation.",
    ),
    ("ORB02", "TLE Line 1", "Standard 69-character NORAD TLE line 1, including its checksum."),
    ("ORB03", "TLE Line 2", "Standard 69-character NORAD TLE line 2, including its checksum."),
    (
        "ORB04",
        "Semi-major Axis",
        "Orbit semi-major axis measured from Earth center; must exceed 6378.137 km.",
    ),
    ("ORB05", "Orbit Eccentricity", "Elliptic orbit shape parameter in the interval [0, 1)."),
    ("ORB06", "Orbit Inclination", "Angle between the orbital and equatorial planes [0–180 deg]."),
    ("ORB07", "RAAN", "Right ascension of the ascending node [deg]."),
    ("ORB08", "Argument of Perigee", "Angle from ascending node to periapsis [deg]."),
    ("SEN01", "Sensor Geometry", "Selects rectangular or conical optical field-of-view geometry."),
    ("SEN02", "Across-Track FOV", "Full field of view across the flight direction [deg]."),
    ("SEN03", "Along-Track FOV", "Full field of view along the flight direction [deg]."),
    ("SEN04", "Cone Half-Angle", "Angular radius of a conical optical field of view [deg]."),
    ("SEN05", "Mounting Rotation", "Euler YPR rotation from Sensor frame into Body frame [deg]."),
    ("SEN06", "Mounting Offset", "Optical nodal-point translation in body coordinates [m]."),
    (
        "FMC01",
        "FMC Mode",
        "Forward Motion Compensation mode: Off, Slowdown Factor, or Ground Lock.",
    ),
    (
        "FMC02",
        "Slowdown Factor",
        "Requested fractional reduction in along-track footprint speed [0–1].",
    ),
    ("FMC03", "Ground Lock", "Holds the acquired ground intercept; this is not target tracking."),
    ("FMC04", "FMC Window", "Mission interval during which FMC pointing is active [s]."),
    ("FMC05", "Transition Ramp", "Duration of each quintic C2 acquisition and release ramp [s]."),
    ("FMC06", "Max Off-Nadir Pitch", "Safety limit on FMC off-nadir pointing angle [deg]."),
    (
        "FMC07",
        "Achieved Ground Speed",
        "Ground speed measured from the solved WGS84 footprint series.",
    ),
    (
        "FMC08",
        "Maximum Feasible Slowdown",
        "On-demand actuator-limited slowdown recommendation; never applied automatically.",
    ),
)


def _catalog_records() -> dict[str, ParameterHelp]:
    """Load the normative Markdown catalogue when running from a source tree."""
    path = resource_path("docs", "ux_ui_parameter_help_catalog.md")
    if not path.is_file():
        packaged = Path(__file__).with_name("parameter_help_catalog.json")
        return {
            key: ParameterHelp(**record)
            for key, record in json.loads(packaged.read_text(encoding="utf-8")).items()
        }
    records: dict[str, ParameterHelp] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not re.match(r"^\|\s*[A-Z]{2}\d{2}\b", line):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 4:
            continue
        match = re.match(r"([A-Z]{2}\d{2})", cells[0])
        if not match:
            continue
        field_id = match.group(1)
        label = re.sub(r"[`*_]", "", cells[1]).strip()
        short = re.sub(r"[`*_]", "", cells[3]).strip()
        if label and short:
            records[field_id] = ParameterHelp(field_id, label, short)
    return records


class ParameterHelpRegistry:
    """Stable lookup for concise help copy."""

    _records: ClassVar[dict[str, ParameterHelp]] = {
        **_catalog_records(),
        **{row[0]: ParameterHelp(*row) for row in _DATA},
    }
    _by_label: ClassVar[dict[str, ParameterHelp]] = {
        alias.casefold(): record
        for record in _records.values()
        for alias in (record.label, *record.aliases)
    }

    @classmethod
    def get(cls, field_id: str) -> ParameterHelp:
        return cls._records[field_id]

    @classmethod
    def for_label(cls, label: str) -> typing.Optional[ParameterHelp]:
        cleaned = re.sub(r"\s*ⓘ\s*$", "", label).strip().rstrip(":").casefold()
        return cls._by_label.get(cleaned)


def _decorate(label: QLabel, field: typing.Optional[QWidget], record: ParameterHelp) -> None:
    plain = re.sub(r"\s*ⓘ\s*$", "", label.text()).rstrip()
    label.setText(f"{plain}  ⓘ")
    label.setToolTip(record.short)
    label.setAccessibleName(f"Help: {record.label}")
    label.setProperty("field_id", record.field_id)
    if field is not None:
        field.setToolTip(record.short)
        field.setAccessibleDescription(record.short)
        field.setProperty("field_id", record.field_id)
        for child in field.findChildren(QWidget):
            if not child.toolTip():
                child.setToolTip(record.short)
                child.setAccessibleDescription(record.short)
                child.setProperty("field_id", record.field_id)


def install_parameter_help(root: QWidget) -> None:
    """Decorate known form labels and checkboxes under *root* idempotently."""
    candidates = [root, *root.findChildren(QWidget)]
    seen: set[int] = set()
    for owner in candidates:
        layout_attr = getattr(owner, "layout", None)
        layout = layout_attr() if callable(layout_attr) else layout_attr
        if not isinstance(layout, QFormLayout) or id(layout) in seen:
            continue
        seen.add(id(layout))
        for row in range(layout.rowCount()):
            label_item = layout.itemAt(row, QFormLayout.ItemRole.LabelRole)
            field_item = layout.itemAt(row, QFormLayout.ItemRole.FieldRole)
            label = label_item.widget() if label_item else None
            field = field_item.widget() if field_item else None
            if isinstance(label, QLabel):
                explicit_id = field.property("field_id") if field is not None else None
                record = (
                    ParameterHelpRegistry.get(explicit_id)
                    if explicit_id in ParameterHelpRegistry._records
                    else ParameterHelpRegistry.for_label(label.text())
                )
                if record:
                    _decorate(label, field, record)
    for label in root.findChildren(QLabel):
        record = ParameterHelpRegistry.for_label(label.text())
        if record:
            _decorate(label, None, record)
    # Horizontal control rows (for example Fidelity, Runs/Seed and sizing
    # margin) do not have QFormLayout roles.  Bind a known label to the next
    # editable widget in the same layout.
    for owner in candidates:
        layout_attr = getattr(owner, "layout", None)
        layout = layout_attr() if callable(layout_attr) else layout_attr
        if layout is None or isinstance(layout, QFormLayout):
            continue
        pending: typing.Optional[ParameterHelp] = None
        for index in range(layout.count()):
            widget = layout.itemAt(index).widget()
            if isinstance(widget, QLabel):
                pending = ParameterHelpRegistry.for_label(widget.text())
            elif widget is not None and pending is not None:
                if not widget.property("field_id"):
                    widget.setToolTip(pending.short)
                    widget.setAccessibleDescription(pending.short)
                    widget.setProperty("field_id", pending.field_id)
                pending = None
    for check in root.findChildren(QCheckBox):
        if check.property("field_id"):
            continue
        record = ParameterHelpRegistry.for_label(check.text())
        if record:
            check.setToolTip(record.short)
            check.setAccessibleDescription(record.short)
            check.setProperty("field_id", record.field_id)


def install_table_header_help(table: QTableWidget, field_ids: tuple[str, ...]) -> None:
    for column, field_id in enumerate(field_ids):
        if column >= table.columnCount() or field_id not in ParameterHelpRegistry._records:
            continue
        item = table.horizontalHeaderItem(column)
        if item is None:
            continue
        record = ParameterHelpRegistry.get(field_id)
        item.setText(re.sub(r"\s*ⓘ$", "", item.text()).rstrip() + "  ⓘ")
        item.setToolTip(record.short)
        item.setData(256, field_id)


def bind_parameter_help(widget: QWidget, field_id: str) -> None:
    """Bind a widget that has no standalone QFormLayout label."""
    record = ParameterHelpRegistry.get(field_id)
    widget.setToolTip(record.short)
    widget.setAccessibleDescription(record.short)
    widget.setProperty("field_id", field_id)
