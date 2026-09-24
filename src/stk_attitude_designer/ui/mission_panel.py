from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .._compat import compat_zip as zip
from ..domain.project import ProjectConfig, ReferenceFrame
from .parameter_help import bind_parameter_help


def _double(low=0.001, high=1e7, decimals=3):
    box = QDoubleSpinBox()
    box.setRange(low, high)
    box.setDecimals(decimals)
    return box


class MissionPanel(QWidget):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loading = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        mission = QGroupBox("Mission configuration")
        form = QFormLayout(mission)
        self.name = QLineEdit()
        self.epoch = QLineEdit()
        self.duration = _double(0.001)
        self.dt = _double(0.0001, 1e4, 4)
        self.central_body = QLineEdit()
        self.frame = QComboBox()
        self.frame.addItems([x.value for x in ReferenceFrame])
        self.sequence = QComboBox()
        self.sequence.addItem("321")
        self.fps = QSpinBox()
        self.fps.setRange(1, 240)
        for label, widget in (
            ("Project name", self.name),
            ("Scenario epoch (UTC)", self.epoch),
            ("Duration [s]", self.duration),
            ("Calculation dt [s]", self.dt),
            ("Central body", self.central_body),
            ("Reference frame", self.frame),
            ("YPR sequence", self.sequence),
            ("Preview FPS", self.fps),
        ):
            form.addRow(label, widget)
        self.advanced_group = QGroupBox("Advanced mission and STK export")
        af = QFormLayout(self.advanced_group)
        self.axes = QLineEdit()
        self.axes.setPlaceholderText("Optional, e.g. AWB VVLH")
        self.interpolation = QComboBox()
        self.interpolation.addItem("Lagrange")
        self.order = QSpinBox()
        self.order.setRange(1, 20)
        self.format = QComboBox()
        self.format.addItem("AttitudeTimeQuaternions")
        self.boresight = QComboBox()
        self.boresight.addItems(["+Z", "-Z", "+X", "-X", "+Y", "-Y"])
        for label, widget in (
            ("CoordinateAxes override", self.axes),
            ("Interpolation", self.interpolation),
            ("Order", self.order),
            ("Format", self.format),
        ):
            af.addRow(label, widget)
        layout.addWidget(mission)
        layout.addWidget(self.advanced_group)
        layout.addStretch()
        for w in (self.name, self.epoch, self.central_body, self.axes):
            w.textChanged.connect(self._emit)
        for w in (
            self.duration,
            self.dt,
            self.fps,
            self.frame,
            self.sequence,
            self.interpolation,
            self.order,
            self.format,
            self.boresight,
        ):
            (w.valueChanged if hasattr(w, "valueChanged") else w.currentIndexChanged).connect(
                self._emit
            )
        for widget, field_id in zip(
            (
                self.name,
                self.epoch,
                self.duration,
                self.dt,
                self.central_body,
                self.frame,
                self.sequence,
                self.fps,
                self.axes,
                self.interpolation,
                self.order,
                self.format,
                self.boresight,
            ),
            (
                "PR01",
                "PR02",
                "PR03",
                "PR04",
                "PR05",
                "PR06",
                "PR07",
                "PR08",
                "EX01",
                "EX02",
                "EX03",
                "EX04",
                "PR09",
            ),
            strict=True,
        ):
            bind_parameter_help(widget, field_id)

    def _emit(self, *_) -> None:
        if not self._loading:
            self.changed.emit()

    def load(self, c: ProjectConfig) -> None:
        self._loading = True
        self.name.setText(c.project_name)
        self.epoch.setText(c.scenario_epoch_utc)
        self.duration.setValue(c.duration_s)
        self.dt.setValue(c.calculation_dt_s)
        self.central_body.setText(c.central_body)
        self.frame.setCurrentText(c.reference_frame.value)
        self.sequence.setCurrentText(c.ypr_sequence)
        self.fps.setValue(c.preview_fps)
        self.axes.setText(c.custom_stk_axes)
        self.interpolation.setCurrentText(c.interpolation_method)
        self.order.setValue(c.interpolation_order)
        self.format.setCurrentText(c.export_format)
        self.boresight.setCurrentText(c.boresight_axis)
        self._loading = False

    def apply(self, c: ProjectConfig) -> None:
        c.project_name = self.name.text().strip() or "Untitled"
        c.scenario_epoch_utc = self.epoch.text().strip()
        c.duration_s = self.duration.value()
        c.calculation_dt_s = self.dt.value()
        c.central_body = self.central_body.text().strip() or "Earth"
        c.reference_frame = ReferenceFrame(self.frame.currentText())
        c.ypr_sequence = self.sequence.currentText()
        c.preview_fps = self.fps.value()
        c.custom_stk_axes = self.axes.text().strip()
        c.interpolation_method = self.interpolation.currentText()
        c.interpolation_order = self.order.value()
        c.export_format = self.format.currentText()
        c.boresight_axis = self.boresight.currentText()

    def set_advanced_mode(self, advanced: bool) -> None:
        self.advanced_group.setVisible(advanced)
