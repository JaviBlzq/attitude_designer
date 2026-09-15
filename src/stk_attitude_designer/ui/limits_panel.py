from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QDoubleSpinBox, QGridLayout, QGroupBox, QWidget

from .._compat import compat_zip as zip
from ..domain.limits import AttitudeLimits
from .parameter_help import bind_parameter_help


class LimitsPanel(QWidget):
    changed = Signal()
    FIELDS = (
        ("max_abs_roll_deg", "|Roll| [deg]"),
        ("max_abs_pitch_deg", "|Pitch| [deg]"),
        ("max_abs_yaw_deg", "|Yaw| [deg]"),
        ("max_body_rate_deg_s", "|Body rate| [deg/s]"),
        ("max_body_accel_deg_s2", "|Body accel| [deg/s²]"),
        ("max_body_jerk_deg_s3", "|Body jerk| [deg/s³]"),
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loading = False
        self.controls = {}
        group = QGroupBox("Constraint settings")
        grid = QGridLayout(group)
        for row, (name, label) in enumerate(self.FIELDS):
            check = QCheckBox(label)
            value = QDoubleSpinBox()
            value.setRange(0.000001, 1e6)
            value.setDecimals(4)
            grid.addWidget(check, row, 0)
            grid.addWidget(value, row, 1)
            self.controls[name] = (check, value)
            check.toggled.connect(self._emit)
            value.valueChanged.connect(self._emit)
        layout = QGridLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addWidget(group)
        for (name, _), field_id in zip(self.FIELDS, ("LI01", "LI02", "LI03", "LI04", "LI05", "LI06"), strict=True):
            check, value = self.controls[name]
            bind_parameter_help(check, field_id)
            bind_parameter_help(value, field_id)

    def _emit(self, *_):
        if not self._loading:
            self.changed.emit()

    def load(self, limits: AttitudeLimits):
        self._loading = True
        for name, (check, value) in self.controls.items():
            setting = getattr(limits, name)
            check.setChecked(setting.enabled)
            value.setValue(setting.value)
        self._loading = False

    def apply(self, limits: AttitudeLimits):
        for name, (check, value) in self.controls.items():
            setting = getattr(limits, name)
            setting.enabled = check.isChecked()
            setting.value = value.value()
