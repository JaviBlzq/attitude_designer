"""Dynamic professional engineering editor for all attitude maneuvers."""

from __future__ import annotations

import typing

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..domain.maneuvers import (
    Axis,
    CustomManeuver,
    DefineBy,
    HoldManeuver,
    InitialDirection,
    InitialPosition,
    Maneuver,
    ProfileKind,
    RepeatMode,
    ScanManeuver,
    SlewManeuver,
    TimingMode,
)
from .theme import TEXT_MUTED


def _make_spin(
    low: float, high: float, suffix: str, decimals: int = 2, step: float = 1.0
) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(low, high)
    box.setDecimals(decimals)
    box.setSingleStep(step)
    box.setSuffix(f" {suffix}" if suffix else "")
    return box


class ManeuverEditor(QWidget):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.maneuver: typing.Optional[Maneuver] = None
        self._loading = False
        self.basic_mode = True

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Scroll container for compact high-density editing
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)

        self.container = QWidget()
        self.layout = QVBoxLayout(self.container)
        self.layout.setContentsMargins(6, 6, 6, 6)
        self.layout.setSpacing(8)

        scroll.setWidget(self.container)
        main_layout.addWidget(scroll)

        self._show_empty()

    def _show_empty(self) -> None:
        self._clear_layout()
        lbl = QLabel("Select a maneuver from the list or click 'Add Maneuver' to configure.")
        lbl.setStyleSheet(f"color: {TEXT_MUTED}; font-style: italic; padding: 20px;")
        lbl.setWordWrap(True)
        self.layout.addWidget(lbl)
        self.layout.addStretch()

    def _clear_layout(self) -> None:
        while self.layout.count():
            item = self.layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def set_maneuver(self, m: typing.Optional[Maneuver]) -> None:
        self._loading = True
        self.maneuver = m
        self._clear_layout()

        if m is None:
            self._show_empty()
            self._loading = False
            return

        # Name Header
        header_box = QGroupBox("Maneuver Identity")
        h_layout = QHBoxLayout(header_box)
        h_layout.setContentsMargins(8, 10, 8, 8)
        self.txt_name = QLineEdit(m.name)
        self.txt_name.setPlaceholderText("Maneuver Name")
        self.txt_name.textChanged.connect(self._on_name_changed)
        h_layout.addWidget(QLabel("Name:"))
        h_layout.addWidget(self.txt_name)
        self.layout.addWidget(header_box)

        if isinstance(m, ScanManeuver):
            self._build_scan_ui(m)
        elif isinstance(m, SlewManeuver):
            self._build_slew_ui(m)
        elif isinstance(m, HoldManeuver):
            self._build_hold_ui(m)
        elif isinstance(m, CustomManeuver):
            self._build_custom_ui(m)

        self.layout.addStretch()
        self._loading = False
        from .parameter_help import install_parameter_help

        install_parameter_help(self.container)

    def set_basic_mode(self, basic: bool) -> None:
        """Rebuild the selected inspector using the Basic/Advanced field contract."""
        if self.basic_mode == basic:
            return
        self.basic_mode = basic
        self.set_maneuver(self.maneuver)

    def _build_scan_ui(self, m: ScanManeuver) -> None:
        # 1. Motion
        box_motion = QGroupBox("Motion")
        f_motion = QFormLayout(box_motion)
        f_motion.setContentsMargins(8, 12, 8, 8)
        f_motion.setSpacing(4)

        self.cmb_axis = QComboBox()
        self.cmb_axis.addItems([Axis.ROLL.value, Axis.PITCH.value, Axis.YAW.value])
        self.cmb_axis.setCurrentText(m.axis.value)
        self.cmb_axis.currentTextChanged.connect(lambda v: self._update_attr("axis", Axis(v)))

        self.spn_min = _make_spin(-360.0, 360.0, "deg", 2, 1.0)
        self.spn_min.setValue(m.min_angle_deg)
        self.spn_min.valueChanged.connect(lambda v: self._update_attr("min_angle_deg", v))

        self.spn_max = _make_spin(-360.0, 360.0, "deg", 2, 1.0)
        self.spn_max.setValue(m.max_angle_deg)
        self.spn_max.valueChanged.connect(lambda v: self._update_attr("max_angle_deg", v))

        self.spn_start = _make_spin(0.0, 1e7, "s", 2, 1.0)
        self.spn_start.setValue(m.start_time_s)
        self.spn_start.valueChanged.connect(lambda v: self._update_attr("start_time_s", v))

        f_motion.addRow("Axis:", self.cmb_axis)
        f_motion.addRow("Range Min:", self.spn_min)
        f_motion.addRow("Range Max:", self.spn_max)
        f_motion.addRow("Start Time:", self.spn_start)
        self.layout.addWidget(box_motion)

        # 2. Repeat Mode
        box_repeat = QGroupBox("Repeat")
        f_repeat = QFormLayout(box_repeat)
        f_repeat.setContentsMargins(8, 12, 8, 8)
        f_repeat.setSpacing(4)

        self.cmb_repeat = QComboBox()
        self.cmb_repeat.addItems(
            [
                RepeatMode.ENTIRE_SIMULATION.value,
                RepeatMode.CYCLES.value,
                RepeatMode.DURATION.value,
            ]
        )
        rep_val = getattr(m, "repeat_mode", RepeatMode.ENTIRE_SIMULATION)
        self.cmb_repeat.setCurrentText(rep_val.value)

        self.spn_cycles = _make_spin(0.5, 1e5, "cycles", 1, 0.5)
        self.spn_cycles.setValue(m.cycles)
        self.spn_cycles.valueChanged.connect(lambda v: self._update_attr("cycles", v))

        self.spn_duration = _make_spin(0.1, 1e7, "s", 2, 5.0)
        self.spn_duration.setValue(m.duration_s)
        self.spn_duration.valueChanged.connect(lambda v: self._update_attr("duration_s", v))

        f_repeat.addRow("Repeat Mode:", self.cmb_repeat)
        self.row_cycles = (QLabel("Cycles:"), self.spn_cycles)
        self.row_dur = (QLabel("Duration:"), self.spn_duration)
        f_repeat.addRow(self.row_cycles[0], self.row_cycles[1])
        f_repeat.addRow(self.row_dur[0], self.row_dur[1])

        self.cmb_repeat.currentTextChanged.connect(self._on_repeat_mode_changed)
        self._update_repeat_visibility(rep_val)
        self.layout.addWidget(box_repeat)

        # 3. Profile
        box_profile = QGroupBox("Profile")
        f_profile = QFormLayout(box_profile)
        f_profile.setContentsMargins(8, 12, 8, 8)
        f_profile.setSpacing(4)

        self.cmb_profile = QComboBox()
        self.cmb_profile.addItems(
            [
                ProfileKind.TRIANGLE.value,
                ProfileKind.SINUSOIDAL.value,
                ProfileKind.BCB.value,
                ProfileKind.BANG_BANG.value,
                ProfileKind.S_CURVE.value,
                ProfileKind.QUINTIC.value,
            ]
        )
        self.cmb_profile.setCurrentText(m.profile.value)
        self.cmb_profile.currentTextChanged.connect(self._on_profile_changed)
        f_profile.addRow("Kinematic Shape:", self.cmb_profile)
        self.layout.addWidget(box_profile)

        # 4. Motion Definition & Constraints
        self.box_def = QGroupBox("Motion Definition")
        self.f_def = QFormLayout(self.box_def)
        self.f_def.setContentsMargins(8, 12, 8, 8)
        self.f_def.setSpacing(4)

        self.cmb_define = QComboBox()
        self.cmb_define.addItems(
            [
                DefineBy.RATE.value,
                DefineBy.PERIOD.value,
                DefineBy.CONSTRAINTS.value,
            ]
        )
        def_val = getattr(m, "define_by", DefineBy.RATE)
        self.cmb_define.setCurrentText(def_val.value)
        self.cmb_define.currentTextChanged.connect(self._on_define_by_changed)
        self.f_def.addRow("Define By:", self.cmb_define)

        self.spn_rate = _make_spin(0.0001, 1000.0, "deg/s", 3, 0.1)
        self.spn_rate.setValue(m.max_rate_deg_s)
        self.spn_rate.valueChanged.connect(lambda v: self._update_attr("max_rate_deg_s", v))

        self.spn_period = _make_spin(0.01, 1e6, "s", 2, 5.0)
        self.spn_period.setValue(m.period_s)
        self.spn_period.valueChanged.connect(lambda v: self._update_attr("period_s", v))

        self.spn_accel = _make_spin(0.0001, 500.0, "deg/s²", 4, 0.05)
        self.spn_accel.setValue(m.max_accel_deg_s2)
        self.spn_accel.valueChanged.connect(lambda v: self._update_attr("max_accel_deg_s2", v))

        self.spn_jerk = _make_spin(0.0001, 500.0, "deg/s³", 4, 0.02)
        self.spn_jerk.setValue(m.max_jerk_deg_s3)
        self.spn_jerk.valueChanged.connect(lambda v: self._update_attr("max_jerk_deg_s3", v))

        self.spn_dwell_min = _make_spin(0.0, 1e4, "s", 2, 1.0)
        self.spn_dwell_min.setValue(m.dwell_at_min_s)
        self.spn_dwell_min.valueChanged.connect(lambda v: self._update_attr("dwell_at_min_s", v))

        self.spn_dwell_max = _make_spin(0.0, 1e4, "s", 2, 1.0)
        self.spn_dwell_max.setValue(m.dwell_at_max_s)
        self.spn_dwell_max.valueChanged.connect(lambda v: self._update_attr("dwell_at_max_s", v))

        self.lbl_rate = QLabel("Angular Rate:")
        self.lbl_period = QLabel("Period:")
        self.lbl_accel = QLabel("Max Accel:")
        self.lbl_jerk = QLabel("Max Jerk:")
        self.lbl_dwell_min = QLabel("Dwell at Min:")
        self.lbl_dwell_max = QLabel("Dwell at Max:")

        self.f_def.addRow(self.lbl_rate, self.spn_rate)
        self.f_def.addRow(self.lbl_period, self.spn_period)
        self.f_def.addRow(self.lbl_accel, self.spn_accel)
        self.f_def.addRow(self.lbl_jerk, self.spn_jerk)
        self.f_def.addRow(self.lbl_dwell_min, self.spn_dwell_min)
        self.f_def.addRow(self.lbl_dwell_max, self.spn_dwell_max)

        self._update_def_visibility(def_val, m.profile)
        self.layout.addWidget(self.box_def)

        # 5. Start State
        box_start = QGroupBox("Start State")
        f_start = QFormLayout(box_start)
        f_start.setContentsMargins(8, 12, 8, 8)
        f_start.setSpacing(4)

        self.cmb_init_pos = QComboBox()
        self.cmb_init_pos.addItems(
            [
                InitialPosition.MINIMUM.value,
                InitialPosition.CENTER.value,
                InitialPosition.MAXIMUM.value,
                InitialPosition.CUSTOM.value,
            ]
        )
        pos_val = getattr(m, "initial_position", InitialPosition.MINIMUM)
        self.cmb_init_pos.setCurrentText(pos_val.value)
        self.cmb_init_pos.currentTextChanged.connect(self._on_init_pos_changed)

        self.spn_custom_start = _make_spin(-360.0, 360.0, "deg", 2, 1.0)
        self.spn_custom_start.setValue(getattr(m, "custom_start_deg", 0.0))
        self.spn_custom_start.valueChanged.connect(
            lambda v: self._update_attr("custom_start_deg", v)
        )

        self.cmb_init_dir = QComboBox()
        self.cmb_init_dir.addItems(
            [InitialDirection.INCREASING.value, InitialDirection.DECREASING.value]
        )
        self.cmb_init_dir.setCurrentText(
            InitialDirection.INCREASING.value
            if m.initial_direction >= 0
            else InitialDirection.DECREASING.value
        )
        self.cmb_init_dir.currentTextChanged.connect(
            lambda v: self._update_attr(
                "initial_direction", 1 if v == InitialDirection.INCREASING.value else -1
            )
        )

        f_start.addRow("Initial Position:", self.cmb_init_pos)
        self.lbl_custom_start = QLabel("Start Angle:")
        f_start.addRow(self.lbl_custom_start, self.spn_custom_start)
        f_start.addRow("Initial Direction:", self.cmb_init_dir)

        self._update_start_pos_visibility(pos_val)
        self.layout.addWidget(box_start)
        box_start.setVisible(not self.basic_mode)

    def _update_repeat_visibility(self, mode: RepeatMode) -> None:
        is_cycles = mode == RepeatMode.CYCLES
        is_dur = mode == RepeatMode.DURATION
        self.row_cycles[0].setVisible(is_cycles)
        self.row_cycles[1].setVisible(is_cycles)
        self.row_dur[0].setVisible(is_dur)
        self.row_dur[1].setVisible(is_dur)

    def _on_repeat_mode_changed(self, text: str) -> None:
        mode = RepeatMode(text)
        self._update_attr("repeat_mode", mode)
        self._update_repeat_visibility(mode)

    def _on_profile_changed(self, text: str) -> None:
        prof = ProfileKind(text)
        self._update_attr("profile", prof)
        def_val = getattr(self.maneuver, "define_by", DefineBy.RATE)
        self._update_def_visibility(def_val, prof)

    def _on_define_by_changed(self, text: str) -> None:
        def_by = DefineBy(text)
        self._update_attr("define_by", def_by)
        self._update_attr(
            "timing_mode",
            TimingMode.CONSTRAINT if def_by == DefineBy.CONSTRAINTS else TimingMode.DURATION,
        )
        prof = getattr(self.maneuver, "profile", ProfileKind.TRIANGLE)
        self._update_def_visibility(def_by, prof)

    def _update_def_visibility(self, def_by: DefineBy, prof: ProfileKind) -> None:
        is_rate = def_by == DefineBy.RATE
        is_period = def_by == DefineBy.PERIOD
        is_constraints = def_by == DefineBy.CONSTRAINTS

        # Rate
        show_rate = is_rate or (is_constraints and prof not in (ProfileKind.BANG_BANG,))
        self.lbl_rate.setVisible(show_rate)
        self.spn_rate.setVisible(show_rate)

        # Period
        self.lbl_period.setVisible(is_period)
        self.spn_period.setVisible(is_period)

        # Accel
        show_accel = is_constraints or prof in (
            ProfileKind.BCB,
            ProfileKind.BANG_BANG,
            ProfileKind.S_CURVE,
        )
        if prof in (ProfileKind.TRIANGLE, ProfileKind.LINEAR):
            show_accel = False
        self.lbl_accel.setVisible(show_accel)
        self.spn_accel.setVisible(show_accel)

        # Jerk
        show_jerk = prof in (ProfileKind.S_CURVE,) and (is_constraints or is_rate)
        self.lbl_jerk.setVisible(show_jerk)
        self.spn_jerk.setVisible(show_jerk)
        show_dwell = not self.basic_mode
        self.lbl_dwell_min.setVisible(show_dwell)
        self.spn_dwell_min.setVisible(show_dwell)
        self.lbl_dwell_max.setVisible(show_dwell)
        self.spn_dwell_max.setVisible(show_dwell)

    def _on_init_pos_changed(self, text: str) -> None:
        pos = InitialPosition(text)
        self._update_attr("initial_position", pos)
        self._update_start_pos_visibility(pos)

    def _update_start_pos_visibility(self, pos: InitialPosition) -> None:
        is_custom = pos == InitialPosition.CUSTOM
        self.lbl_custom_start.setVisible(is_custom)
        self.spn_custom_start.setVisible(is_custom)

    def _build_slew_ui(self, m: SlewManeuver) -> None:
        # Targets
        box_targets = QGroupBox("Target Orientation")
        f_targets = QFormLayout(box_targets)
        f_targets.setContentsMargins(8, 12, 8, 8)
        f_targets.setSpacing(4)

        self.spn_target_roll = _make_spin(-360.0, 360.0, "deg", 2, 1.0)
        self.spn_target_roll.setValue(m.target_roll_deg)
        self.spn_target_roll.valueChanged.connect(lambda v: self._update_attr("target_roll_deg", v))

        self.spn_target_pitch = _make_spin(-360.0, 360.0, "deg", 2, 1.0)
        self.spn_target_pitch.setValue(m.target_pitch_deg)
        self.spn_target_pitch.valueChanged.connect(
            lambda v: self._update_attr("target_pitch_deg", v)
        )

        self.spn_target_yaw = _make_spin(-360.0, 360.0, "deg", 2, 1.0)
        self.spn_target_yaw.setValue(m.target_yaw_deg)
        self.spn_target_yaw.valueChanged.connect(lambda v: self._update_attr("target_yaw_deg", v))

        self.spn_slew_start = _make_spin(0.0, 1e7, "s", 2, 1.0)
        self.spn_slew_start.setValue(m.start_time_s)
        self.spn_slew_start.valueChanged.connect(lambda v: self._update_attr("start_time_s", v))

        f_targets.addRow("Target Roll:", self.spn_target_roll)
        f_targets.addRow("Target Pitch:", self.spn_target_pitch)
        f_targets.addRow("Target Yaw:", self.spn_target_yaw)
        f_targets.addRow("Start Time:", self.spn_slew_start)

        # Axes checkboxes
        axes_layout = QHBoxLayout()
        for ax in ("Roll", "Pitch", "Yaw"):
            chk = QCheckBox(ax)
            chk.setChecked(ax in m.axes)
            chk.toggled.connect(lambda c, a=ax: self._on_axis_toggled(a, c))
            axes_layout.addWidget(chk)
        f_targets.addRow("Active Axes:", axes_layout)

        self.chk_sync = QCheckBox("Synchronize Axes (Equal Duration)")
        self.chk_sync.setChecked(m.synchronized_axes)
        self.chk_sync.toggled.connect(lambda c: self._update_attr("synchronized_axes", c))
        f_targets.addRow("", self.chk_sync)
        self.layout.addWidget(box_targets)

        # Profile & Kinematics
        box_kin = QGroupBox("Kinematics & Profile")
        f_kin = QFormLayout(box_kin)
        f_kin.setContentsMargins(8, 12, 8, 8)
        f_kin.setSpacing(4)

        self.cmb_slew_profile = QComboBox()
        self.cmb_slew_profile.addItems(
            [
                ProfileKind.S_CURVE.value,
                ProfileKind.BCB.value,
                ProfileKind.BANG_BANG.value,
                ProfileKind.QUINTIC.value,
                ProfileKind.LINEAR.value,
            ]
        )
        self.cmb_slew_profile.setCurrentText(m.profile.value)
        self.cmb_slew_profile.currentTextChanged.connect(self._on_slew_profile_changed)

        self.cmb_slew_timing = QComboBox()
        self.cmb_slew_timing.addItems([TimingMode.CONSTRAINT.value, TimingMode.DURATION.value])
        self.cmb_slew_timing.setCurrentText(m.timing_mode.value)
        self.cmb_slew_timing.currentTextChanged.connect(self._on_slew_timing_changed)

        self.spn_slew_dur = _make_spin(0.01, 1e6, "s", 2, 1.0)
        self.spn_slew_dur.setValue(m.duration_s)
        self.spn_slew_dur.valueChanged.connect(lambda v: self._update_attr("duration_s", v))

        self.spn_slew_rate = _make_spin(0.001, 1000.0, "deg/s", 3, 0.5)
        self.spn_slew_rate.setValue(m.max_rate_deg_s)
        self.spn_slew_rate.valueChanged.connect(lambda v: self._update_attr("max_rate_deg_s", v))

        self.spn_slew_accel = _make_spin(0.0001, 500.0, "deg/s²", 4, 0.1)
        self.spn_slew_accel.setValue(m.max_accel_deg_s2)
        self.spn_slew_accel.valueChanged.connect(lambda v: self._update_attr("max_accel_deg_s2", v))

        self.spn_slew_jerk = _make_spin(0.0001, 500.0, "deg/s³", 4, 0.05)
        self.spn_slew_jerk.setValue(m.max_jerk_deg_s3)
        self.spn_slew_jerk.valueChanged.connect(lambda v: self._update_attr("max_jerk_deg_s3", v))

        f_kin.addRow("Profile Shape:", self.cmb_slew_profile)
        f_kin.addRow("Timing Mode:", self.cmb_slew_timing)
        self.lbl_slew_dur = QLabel("Target Duration:")
        f_kin.addRow(self.lbl_slew_dur, self.spn_slew_dur)
        self.lbl_slew_rate = QLabel("Max Rate:")
        self.lbl_slew_accel = QLabel("Max Accel:")
        self.lbl_slew_jerk = QLabel("Max Jerk:")
        f_kin.addRow(self.lbl_slew_rate, self.spn_slew_rate)
        f_kin.addRow(self.lbl_slew_accel, self.spn_slew_accel)
        f_kin.addRow(self.lbl_slew_jerk, self.spn_slew_jerk)

        self._update_slew_timing_visibility(m.timing_mode)
        self._update_slew_profile_visibility(m.profile)
        self.layout.addWidget(box_kin)

    def _on_slew_profile_changed(self, text: str) -> None:
        profile = ProfileKind(text)
        self._update_attr("profile", profile)
        self._update_slew_profile_visibility(profile)

    def _update_slew_profile_visibility(self, profile: ProfileKind) -> None:
        show_rate = profile not in (ProfileKind.BANG_BANG, ProfileKind.LINEAR)
        show_accel = profile not in (ProfileKind.LINEAR,)
        show_jerk = profile == ProfileKind.S_CURVE
        for label, field, visible in (
            (self.lbl_slew_rate, self.spn_slew_rate, show_rate),
            (self.lbl_slew_accel, self.spn_slew_accel, show_accel),
            (self.lbl_slew_jerk, self.spn_slew_jerk, show_jerk),
        ):
            label.setVisible(visible)
            field.setVisible(visible)

    def _on_slew_timing_changed(self, text: str) -> None:
        mode = TimingMode(text)
        self._update_attr("timing_mode", mode)
        self._update_slew_timing_visibility(mode)

    def _update_slew_timing_visibility(self, mode: TimingMode) -> None:
        is_dur = mode == TimingMode.DURATION
        self.lbl_slew_dur.setVisible(is_dur)
        self.spn_slew_dur.setVisible(is_dur)

    def _on_axis_toggled(self, axis: str, checked: bool) -> None:
        if self._loading or not isinstance(self.maneuver, SlewManeuver):
            return
        if checked and axis not in self.maneuver.axes:
            self.maneuver.axes.append(axis)
            self.changed.emit()
        elif not checked and axis in self.maneuver.axes:
            self.maneuver.axes.remove(axis)
            self.changed.emit()

    def _build_hold_ui(self, m: HoldManeuver) -> None:
        box = QGroupBox("Maintain Attitude (Hold / Stabilize)")
        form = QFormLayout(box)
        form.setContentsMargins(8, 12, 8, 8)
        form.setSpacing(4)

        spn_start = _make_spin(0.0, 1e7, "s", 2, 1.0)
        spn_start.setValue(m.start_time_s)
        spn_start.valueChanged.connect(lambda v: self._update_attr("start_time_s", v))

        spn_dur = _make_spin(0.01, 1e7, "s", 2, 5.0)
        spn_dur.setValue(m.duration_s)
        spn_dur.valueChanged.connect(lambda v: self._update_attr("duration_s", v))

        spn_r = _make_spin(-360.0, 360.0, "deg", 2, 1.0)
        spn_r.setValue(m.roll_deg)
        spn_r.valueChanged.connect(lambda v: self._update_attr("roll_deg", v))

        spn_p = _make_spin(-360.0, 360.0, "deg", 2, 1.0)
        spn_p.setValue(m.pitch_deg)
        spn_p.valueChanged.connect(lambda v: self._update_attr("pitch_deg", v))

        spn_y = _make_spin(-360.0, 360.0, "deg", 2, 1.0)
        spn_y.setValue(m.yaw_deg)
        spn_y.valueChanged.connect(lambda v: self._update_attr("yaw_deg", v))

        self.cmb_hold_source = QComboBox()
        from ..domain.maneuvers import HoldAttitudeSource

        self.cmb_hold_source.addItems([source.value for source in HoldAttitudeSource])
        self.cmb_hold_source.setCurrentText(m.attitude_source.value)
        self.cmb_hold_source.currentTextChanged.connect(
            lambda value: self._update_attr("attitude_source", HoldAttitudeSource(value))
        )
        form.addRow("Start Time:", spn_start)
        form.addRow("Duration:", spn_dur)
        form.addRow("Attitude source:", self.cmb_hold_source)
        axes_row = QWidget()
        axes_layout = QHBoxLayout(axes_row)
        axes_layout.setContentsMargins(0, 0, 0, 0)
        for axis in ("Roll", "Pitch", "Yaw"):
            check = QCheckBox(axis)
            check.setChecked(axis in m.axes)
            check.toggled.connect(lambda checked, name=axis: self._on_hold_axis_toggled(name, checked))
            axes_layout.addWidget(check)
        form.addRow("Active Axes:", axes_row)
        self.hold_explicit_widgets = (spn_r, spn_p, spn_y)
        form.addRow("Roll:", spn_r)
        form.addRow("Pitch:", spn_p)
        form.addRow("Yaw:", spn_y)
        explicit = m.attitude_source == HoldAttitudeSource.EXPLICIT
        for field in self.hold_explicit_widgets:
            field.setEnabled(explicit)
        self.cmb_hold_source.currentTextChanged.connect(
            lambda value: [
                field.setEnabled(value == HoldAttitudeSource.EXPLICIT.value)
                for field in self.hold_explicit_widgets
            ]
        )
        self.layout.addWidget(box)

    def _on_hold_axis_toggled(self, axis: str, checked: bool) -> None:
        if self._loading or not isinstance(self.maneuver, HoldManeuver):
            return
        if checked and axis not in self.maneuver.axes:
            self.maneuver.axes.append(axis)
            self.changed.emit()
        elif not checked and axis in self.maneuver.axes:
            self.maneuver.axes.remove(axis)
            self.changed.emit()

    def _build_custom_ui(self, m: CustomManeuver) -> None:
        box = QGroupBox("Custom Attitude Profile (CSV)")
        form = QFormLayout(box)
        form.setContentsMargins(8, 12, 8, 8)
        form.setSpacing(4)

        edit_path = QLineEdit(m.csv_path)
        edit_path.textChanged.connect(lambda v: self._update_attr("csv_path", v))
        btn_browse = QPushButton("Browse…")
        btn_browse.clicked.connect(lambda: self._browse_csv(edit_path))

        row_csv = QWidget()
        lay_csv = QHBoxLayout(row_csv)
        lay_csv.setContentsMargins(0, 0, 0, 0)
        lay_csv.addWidget(edit_path)
        lay_csv.addWidget(btn_browse)

        spn_start = _make_spin(0.0, 1e7, "s", 2, 1.0)
        spn_start.setValue(m.start_time_s)
        spn_start.valueChanged.connect(lambda v: self._update_attr("start_time_s", v))

        spn_dur = _make_spin(0.01, 1e7, "s", 2, 5.0)
        spn_dur.setValue(m.duration_s)
        spn_dur.valueChanged.connect(lambda v: self._update_attr("duration_s", v))

        form.addRow("CSV Path:", row_csv)
        form.addRow("Start Time:", spn_start)
        form.addRow("Duration:", spn_dur)
        self.layout.addWidget(box)

    def _browse_csv(self, edit: QLineEdit) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import custom attitude CSV", "", "CSV Files (*.csv)"
        )
        if path:
            edit.setText(path)

    def _on_name_changed(self, text: str) -> None:
        if self._loading or self.maneuver is None:
            return
        self.maneuver.name = text.strip() or self.maneuver.name
        self.changed.emit()

    def _update_attr(self, name: str, value: any) -> None:
        if self._loading or self.maneuver is None:
            return
        setattr(self.maneuver, name, value)
        self.changed.emit()
