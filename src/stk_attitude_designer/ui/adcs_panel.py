"""Major Preliminary ADCS configuration, results, and studies workspace."""

from __future__ import annotations

import typing

import matplotlib as mpl
import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .._compat import compat_zip as zip
from ..adcs.config import AdcsConfig, AnalysisFidelity
from ..adcs.inertia import InertiaMode
from ..adcs.solution import AdcsSolution
from . import theme
from .inertia_panel import InertiaPanel
from .monte_carlo_panel import MonteCarloPanel
from .optimization_panel import OptimizationPanel
from .parameter_help import bind_parameter_help
from .payload_panel import PayloadPanel
from .power_panel import PowerPanel
from .theme import apply_plot_theme
from .wheel_panel import WheelPanel


def _spin(minimum=-1e6, maximum=1e6, decimals=6) -> QDoubleSpinBox:
    field = QDoubleSpinBox()
    field.setRange(minimum, maximum)
    field.setDecimals(decimals)
    return field


class AdcsPlotSet(QWidget):
    """Compact plot set driven only by the canonical AdcsSolution."""

    def __init__(self, pages: tuple[tuple[str, str], ...], parent=None):
        super().__init__(parent)
        self.tabs = QTabWidget()
        self.entries: list[tuple[mpl.axes.Axes, FigureCanvasQTAgg]] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.tabs)
        for name, _ in pages:
            figure = Figure(figsize=(6, 3), tight_layout=True)
            canvas = FigureCanvasQTAgg(figure)
            axis = figure.add_subplot(111)
            apply_plot_theme(figure, axis)
            self.tabs.addTab(canvas, name)
            self.entries.append((axis, canvas))
            canvas.mpl_connect("pick_event", self._toggle_line)
        self.pages = pages

    @staticmethod
    def _toggle_line(event):
        original = getattr(event.artist, "_original_line", None)
        if original is None:
            return
        original.set_visible(not original.get_visible())
        event.artist.set_alpha(1.0 if original.get_visible() else 0.25)
        event.canvas.draw_idle()

    def set_data(self, solution: AdcsSolution, datasets):
        for (axis, canvas), (_, ylabel), dataset in zip(
            self.entries, self.pages, datasets, strict=True
        ):
            axis.clear()
            apply_plot_theme(canvas.figure, axis)
            plotted = []
            for values, label in dataset:
                plotted.extend(axis.plot(solution.time_s, values, label=label, linewidth=1.2))
            if "margin" in ylabel.lower():
                axis.axhspan(-100, 0, color=theme.ERROR_BORDER, alpha=0.14, label="Saturated")
                axis.axhspan(0, 20, color=theme.WARNING_BORDER, alpha=0.12, label="Low margin")
            for event in solution.events:
                if "Saturation" in event.type.value:
                    axis.axvline(event.time_s, color=theme.ERROR_BORDER, alpha=0.35, linewidth=0.8)
            axis.set_xlabel("Time [s]")
            axis.set_ylabel(ylabel)
            legend = axis.legend(fontsize=7, loc="best")
            for legend_line, original in zip(legend.get_lines(), plotted, strict=False):
                legend_line.set_picker(5)
                legend_line._original_line = original
            canvas.draw_idle()


class AdcsPanel(QWidget):
    changed = Signal()
    monte_carlo_requested = Signal(object)
    monte_carlo_cancel_requested = Signal()
    optimization_requested = Signal(object)
    optimization_cancel_requested = Signal()
    apply_optimization_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._config = AdcsConfig()
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        header.addWidget(QLabel("Analysis Fidelity"))
        self.fidelity = QComboBox()
        self.fidelity.addItems([mode.value for mode in AnalysisFidelity])
        closed_loop = self.fidelity.findText("closed_loop_aocs")
        if closed_loop >= 0:
            self.fidelity.setItemData(closed_loop, "Closed-Loop 6-DOF AOCS", Qt.ItemDataRole.ToolTipRole)
        header.addWidget(self.fidelity)
        if closed_loop >= 0:
            fidelity_name = QLabel("Closed-Loop 6-DOF AOCS")
            fidelity_name.setStyleSheet(f"color: {theme.TEXT_SECONDARY};")
            fidelity_name.hide()
            self.fidelity.currentIndexChanged.connect(
                lambda index: fidelity_name.setVisible(index == closed_loop)
            )
            header.addWidget(fidelity_name)
        self.advanced = QCheckBox("Advanced")
        header.addWidget(self.advanced)
        self.advanced.setVisible(False)
        self.assumption = QLabel(
            "Fast preliminary engineering analysis — not a closed-loop GNC simulation"
        )
        header.addWidget(self.assumption)
        header.addStretch()
        layout.addLayout(header)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        # Tab: 2. Spacecraft (Inertia, Mass & Geometry)
        self.inertia = InertiaPanel()
        inertia_scroll = QScrollArea()
        inertia_scroll.setWidgetResizable(True)
        inertia_scroll.setWidget(self.inertia)
        self.tabs.addTab(inertia_scroll, "2. Spacecraft")

        # Tab: 3. Actuators (Reaction Wheels, Sizing, Loads & Desaturation)
        actuators_content = QWidget()
        actuators_layout = QVBoxLayout(actuators_content)
        self.wheels = WheelPanel()
        actuators_layout.addWidget(self.wheels)

        dynamics_box = QGroupBox("Disturbance Torques & Momentum Desaturation")
        dyn_layout = QVBoxLayout(dynamics_box)
        disturbance_box = QGroupBox("Simple Disturbance Torque")
        disturbance = QFormLayout(disturbance_box)
        self.disturbance_enabled = QCheckBox("Enable disturbance torques")
        disturbance.addRow(self.disturbance_enabled)
        self.disturbance_fields = {}
        for prefix, label in (("constant", "Constant"), ("sinusoidal", "Sinusoidal amplitude")):
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            fields = []
            for axis in "XYZ":
                field = _spin()
                field.setPrefix(f"{axis}: ")
                row_layout.addWidget(field)
                fields.append(field)
            disturbance.addRow(f"{label} [N·m]", row)
            self.disturbance_fields[prefix] = fields
        self.disturbance_period = _spin(1e-9)
        self.disturbance_phase = _spin(-360, 360)
        disturbance.addRow("Period [s]", self.disturbance_period)
        disturbance.addRow("Phase [deg]", self.disturbance_phase)
        dyn_layout.addWidget(disturbance_box)

        self.physics_fields = {}
        physics_box = QGroupBox("Disturbance Physics")
        physics = QFormLayout(physics_box)
        self.disturbance_mode = QComboBox()
        self.disturbance_mode.addItems(("manual", "physics"))
        self.disturbance_mode.currentIndexChanged.connect(self._update_dependencies)
        self.disturbance_mode.currentIndexChanged.connect(self.changed)
        physics.addRow("Model", self.disturbance_mode)
        self.dipole_fields = []
        for axis in "XYZ":
            field = _spin()
            field.valueChanged.connect(self.changed)
            physics.addRow(f"Residual dipole {axis} [A·m²]", field)
            self.dipole_fields.append(field)
        for key, label in (("cd", "Drag coefficient Cd"), ("cr", "Reflectivity Cr"), ("area_m2", "Area [m²]")):
            field = _spin(0)
            field.valueChanged.connect(self.changed)
            physics.addRow(label, field)
            self.physics_fields[key] = field
        dyn_layout.addWidget(physics_box)

        desat_box = QGroupBox("Automatic Momentum Unload (preliminary)")
        desat = QFormLayout(desat_box)
        self.desat_enabled = QCheckBox("Enable external unloading")
        desat.addRow(self.desat_enabled)
        names = (
            "threshold_fraction",
            "target_fraction",
            "unload_rate_Nms_s",
            "unload_duration_s",
            "cooldown_s",
        )
        labels = (
            "Threshold [fraction]",
            "Target [fraction]",
            "Unload rate [N·m·s/s]",
            "Unload duration [s]",
            "Cooldown [s]",
        )
        self.desat_fields = {name: _spin(0) for name in names}
        for label, field in zip(labels, self.desat_fields.values(), strict=True):
            desat.addRow(label, field)
        dyn_layout.addWidget(desat_box)

        self.warning_margin = _spin(0, 1)
        self.warning_margin.setSingleStep(0.05)
        self.strict_limits = QCheckBox("Actuator exceedance blocks STK export")
        policy = QFormLayout()
        policy.addRow("Low-margin threshold", self.warning_margin)
        policy.addRow(self.strict_limits)
        dyn_layout.addLayout(policy)
        actuators_layout.addWidget(dynamics_box)

        actuators_scroll = QScrollArea()
        actuators_scroll.setWidgetResizable(True)
        actuators_scroll.setWidget(actuators_content)
        self.tabs.addTab(actuators_scroll, "3. Actuators")

        closed_box = QGroupBox("Closed-Loop 6-DOF AOCS")
        closed_form = QFormLayout(closed_box)
        self.closed_fields = {}
        initial_mode = QComboBox()
        initial_mode.addItems(("DETUMBLE", "SAFE_SUN_ACQ", "FINE_NADIR"))
        initial_mode.currentIndexChanged.connect(self.changed)
        closed_form.addRow("Initial mode", initial_mode)
        self.closed_fields["initial_mode"] = initial_mode
        for model, label, noise, units in (
            ("star_tracker", "Star Tracker", "nea_cross_boresight_arcsec", "arcsec"),
            ("gyro", "IMU", "arw_deg_sqrt_hr", "deg/√h"),
            ("sun_sensor", "Sun Sensor", "noise_deg", "deg"),
            ("magnetometer", "Magnetometer", "noise_nT", "nT"),
        ):
            toggle = QCheckBox("Enabled")
            toggle.toggled.connect(self.changed)
            closed_form.addRow(label, toggle)
            self.closed_fields[f"sensors.{model}.enabled"] = toggle
            field = _spin(0)
            field.valueChanged.connect(self.changed)
            closed_form.addRow(f"{label} noise [{units}]", field)
            self.closed_fields[f"sensors.{model}.{noise}"] = field
        for path, label in (
            ("mtq.max_dipole_Am2", "MTQ dipole limit [A·m²]"),
            ("rcs.isp_s", "RCS specific impulse [s]"),
            ("initial_propellant_kg", "RCS initial propellant [kg]"),
        ):
            field = _spin(0)
            field.valueChanged.connect(self.changed)
            closed_form.addRow(label, field)
            self.closed_fields[path] = field
        closed_scroll = QScrollArea()
        closed_scroll.setWidgetResizable(True)
        closed_scroll.setWidget(closed_box)
        self.tabs.addTab(closed_scroll, "Closed-Loop AOCS")

        # Tab: 4. Payload & Power
        payload_power_content = QWidget()
        payload_power_layout = QVBoxLayout(payload_power_content)
        self.payload = PayloadPanel()
        self.power = PowerPanel()
        payload_power_layout.addWidget(self.payload)
        payload_power_layout.addWidget(self.power)
        payload_power_scroll = QScrollArea()
        payload_power_scroll.setWidgetResizable(True)
        payload_power_scroll.setWidget(payload_power_content)
        self.tabs.addTab(payload_power_scroll, "4. Payload & Power")

        results = QWidget()
        results_layout = QVBoxLayout(results)
        self.summary = QLabel("Enable Preliminary ADCS to calculate actuator feasibility.")
        self.summary.setWordWrap(True)
        results_layout.addWidget(self.summary)
        self.adcs_plots = AdcsPlotSet(
            (
                ("Body Torque", "Required body torque [N·m]"),
                ("Torque Magnitude", "|Torque| [N·m]"),
                ("Wheel Torque", "Wheel torque [N·m]"),
                ("Wheel Speed", "Wheel speed [rpm]"),
                ("Wheel Momentum", "Wheel momentum [N·m·s]"),
                ("Margins", "Remaining margin [%]"),
            )
        )
        results_layout.addWidget(self.adcs_plots)
        self.tabs.addTab(results, "ADCS Results")

        payload_results = QWidget()
        payload_results_layout = QVBoxLayout(payload_results)
        self.payload_summary = QLabel("No payload analysis.")
        payload_results_layout.addWidget(self.payload_summary)
        self.payload_plots = AdcsPlotSet((("Usability", "State"), ("Off-Nadir / Jitter", "Value")))
        payload_results_layout.addWidget(self.payload_plots)
        self.tabs.addTab(payload_results, "Payload Results")

        power_results = QWidget()
        power_results_layout = QVBoxLayout(power_results)
        self.power_summary = QLabel("No power-proxy result.")
        power_results_layout.addWidget(self.power_summary)
        self.power_plots = AdcsPlotSet((("Power", "Power [W]"),))
        power_results_layout.addWidget(self.power_plots)
        self.tabs.addTab(power_results, "Power Results")

        self.monte_carlo = MonteCarloPanel()
        self.optimization = OptimizationPanel()
        self.tabs.addTab(self.monte_carlo, "Robustness")
        self.tabs.addTab(self.optimization, "Optimization")

        self.fidelity.currentIndexChanged.connect(self.changed)
        self.advanced.toggled.connect(self._advanced_changed)
        for child in (self.inertia, self.wheels, self.payload, self.power):
            child.changed.connect(self.changed)
        for field in (
            *self.disturbance_fields["constant"],
            *self.disturbance_fields["sinusoidal"],
            self.disturbance_period,
            self.disturbance_phase,
            *self.desat_fields.values(),
            self.warning_margin,
        ):
            field.valueChanged.connect(self.changed)
        for checkbox in (self.disturbance_enabled, self.desat_enabled, self.strict_limits):
            checkbox.toggled.connect(self.changed)
        self.disturbance_enabled.toggled.connect(self._update_dependencies)
        self.desat_enabled.toggled.connect(self._update_dependencies)
        self.monte_carlo.run_requested.connect(self.monte_carlo_requested)
        self.monte_carlo.cancel_requested.connect(self.monte_carlo_cancel_requested)
        self.optimization.run_requested.connect(self.optimization_requested)
        self.optimization.cancel_requested.connect(self.optimization_cancel_requested)
        self.optimization.apply_requested.connect(self.apply_optimization_requested)
        bind_parameter_help(self.fidelity, "PR10")
        bind_parameter_help(self.disturbance_enabled, "DY01")
        for field, field_id in zip(
            (*self.disturbance_fields["constant"], *self.disturbance_fields["sinusoidal"]),
            ("DY02", "DY03", "DY04", "DY05", "DY06", "DY07"),
            strict=True,
        ):
            bind_parameter_help(field, field_id)
        bind_parameter_help(self.disturbance_period, "DY08")
        bind_parameter_help(self.disturbance_phase, "DY09")
        bind_parameter_help(self.desat_enabled, "DS01")
        for field, field_id in zip(
            self.desat_fields.values(), ("DS02", "DS03", "DS04", "DS05", "DS06"), strict=True
        ):
            bind_parameter_help(field, field_id)
        bind_parameter_help(self.warning_margin, "LI07")
        bind_parameter_help(self.strict_limits, "LI08")
        self._update_dependencies()

    def _update_dependencies(self, *_):
        for field in (
            *self.disturbance_fields["constant"],
            *self.disturbance_fields["sinusoidal"],
            self.disturbance_period,
            self.disturbance_phase,
        ):
            field.setEnabled(self.disturbance_enabled.isChecked() and self.disturbance_mode.currentText() == "manual")
        physics_enabled = self.disturbance_enabled.isChecked() and self.disturbance_mode.currentText() == "physics"
        disturbance = getattr(getattr(self, "_config", None), "disturbance", None)
        for name, field in self.physics_fields.items():
            field.setEnabled(physics_enabled and hasattr(disturbance, name))
        for field in self.dipole_fields:
            field.setEnabled(physics_enabled and hasattr(disturbance, "residual_dipole_Am2"))
        for field in self.desat_fields.values():
            field.setEnabled(self.desat_enabled.isChecked())

    def _advanced_changed(self, checked: bool):
        self.inertia.advanced.setChecked(checked)
        self.changed.emit()

    def _sync_closed_fields(self, config, *, load):
        for path, field in self.closed_fields.items():
            target = getattr(config, "closed_loop", None)
            *parents, attr = path.split(".")
            for part in parents:
                target = getattr(target, part, None)
            value = getattr(target, attr, None)
            if load:
                field.setEnabled(value is not None)
                if value is None:
                    continue
                if isinstance(field, QComboBox):
                    field.setCurrentText(getattr(value, "value", value))
                elif isinstance(field, QCheckBox):
                    field.setChecked(value)
                else:
                    field.setValue(float(np.max(value)))
            elif value is not None:
                if isinstance(field, QComboBox):
                    text = field.currentText()
                    setattr(target, attr, type(value)(text) if hasattr(value, "value") else text)
                elif isinstance(field, QCheckBox):
                    setattr(target, attr, field.isChecked())
                elif field.value() != float(np.max(value)):
                    setattr(target, attr, field.value())

    def load(self, config: AdcsConfig):
        self._config = config
        self.blockSignals(True)
        self.fidelity.setCurrentText(config.fidelity.value)
        self.advanced.setChecked(config.advanced_mode)
        self.inertia.load(
            config.inertia,
            config.advanced_mode,
            config.geometry.mass_kg,
            config.inertia_mode,
            config.geometry,
        )
        self.wheels.load(config.wheels, config.wheel_geometry, config.pyramid_cant_angle_deg)
        self.disturbance_enabled.setChecked(config.disturbance.enabled)
        for field, value in zip(
            self.disturbance_fields["constant"], config.disturbance.constant_Nm, strict=True
        ):
            field.setValue(value)
        for field, value in zip(
            self.disturbance_fields["sinusoidal"],
            config.disturbance.sinusoidal_amplitude_Nm,
            strict=True,
        ):
            field.setValue(value)
        self.disturbance_period.setValue(config.disturbance.period_s)
        self.disturbance_phase.setValue(config.disturbance.phase_deg)
        self.desat_enabled.setChecked(config.desaturation.enabled)
        for name, field in self.desat_fields.items():
            field.setValue(getattr(config.desaturation, name))
        self.warning_margin.setValue(config.warning_margin_fraction)
        self.strict_limits.setChecked(config.strict_actuator_limits)
        self.payload.load(config)
        self.disturbance_mode.setCurrentText(getattr(config.disturbance, "mode", "manual"))
        self.disturbance_mode.setEnabled(hasattr(config.disturbance, "mode"))
        for field, value in zip(self.dipole_fields, getattr(config.disturbance, "residual_dipole_Am2", (0, 0, 0)), strict=True):
            field.setValue(value)
        for name, field in self.physics_fields.items():
            field.setValue(getattr(config.disturbance, name, 0))
        self._sync_closed_fields(config, load=True)
        self.power.load(config.power, config)
        self.blockSignals(False)
        self._update_dependencies()

    def apply(self, config: AdcsConfig):
        config.fidelity = AnalysisFidelity(self.fidelity.currentText())
        config.advanced_mode = self.advanced.isChecked()
        config.spacecraft_mass_kg = self.inertia.mass_spin.value()
        config.inertia_mode = InertiaMode(self.inertia.mode_combo.currentData())
        config.geometry = self.inertia.geometry()
        config.spacecraft_mass_kg = config.geometry.mass_kg
        config.inertia = self.inertia.manual_inertia()
        config.wheels = self.wheels.value(config.wheels)
        config.wheel_geometry = self.wheels.geometry
        config.pyramid_cant_angle_deg = self.wheels.cant_angle.value()
        config.disturbance.enabled = self.disturbance_enabled.isChecked()
        config.disturbance.constant_Nm = [
            field.value() for field in self.disturbance_fields["constant"]
        ]
        config.disturbance.sinusoidal_amplitude_Nm = [
            field.value() for field in self.disturbance_fields["sinusoidal"]
        ]
        config.disturbance.period_s = self.disturbance_period.value()
        config.disturbance.phase_deg = self.disturbance_phase.value()
        config.desaturation.enabled = self.desat_enabled.isChecked()
        for name, field in self.desat_fields.items():
            setattr(config.desaturation, name, field.value())
        config.warning_margin_fraction = self.warning_margin.value()
        config.strict_actuator_limits = self.strict_limits.isChecked()
        self.payload.apply(config)
        if hasattr(config.disturbance, "mode"):
            config.disturbance.mode = self.disturbance_mode.currentText()
        if hasattr(config.disturbance, "residual_dipole_Am2"):
            config.disturbance.residual_dipole_Am2 = [field.value() for field in self.dipole_fields]
        for name, field in self.physics_fields.items():
            if hasattr(config.disturbance, name):
                setattr(config.disturbance, name, field.value())
        self._sync_closed_fields(config, load=False)
        self.power.apply(config.power, config)

    def set_solution(self, solution: typing.Optional[AdcsSolution]):
        self.power.set_solution(solution)
        if solution is None:
            self.summary.setText(
                "Kinematics Only mode: preliminary dynamics and actuator analysis skipped."
            )
            self.wheels.update_sizing_data(None)
            for plots in (self.adcs_plots, self.payload_plots, self.power_plots):
                for axis, canvas in plots.entries:
                    axis.clear()
                    apply_plot_theme(canvas.figure, axis)
                    canvas.draw_idle()
            self.payload_summary.setText("Payload: not evaluated.")
            self.power_summary.setText("Power: not evaluated.")
            return
        m = solution.summary_metrics
        self.wheels.update_sizing_data(m)
        if not m.get("controllable", True):
            for plots in (self.adcs_plots, self.payload_plots, self.power_plots):
                for axis, canvas in plots.entries:
                    axis.clear()
                    apply_plot_theme(canvas.figure, axis)
                    canvas.draw_idle()
            self.payload_summary.setText("Payload: unavailable for uncontrollable configuration.")
            self.power_summary.setText("Power: unavailable for uncontrollable configuration.")
            self.summary.setText(
                f"UNCONTROLLABLE (Rank {m.get('allocation_rank', 0)}/3, {m.get('enabled_wheel_count', 0)} wheels enabled)  |  "
                f"Reaction-wheel array cannot provide 3-axis attitude control! Reconfigure wheel axes or enable wheels."
            )
            return
        margin = float(m["minimum_actuator_margin_fraction"])
        feasibility = (
            "FEASIBLE"
            if margin >= self._config.warning_margin_fraction
            else "LOW MARGIN"
            if margin >= 0
            else "WHEEL SATURATION"
        )
        limit = m["limiting_constraint"]
        envelope = m["axis_torque_envelope_Nm"]
        saturation = m["estimated_saturation_time_s"]
        saturation_text = (
            "no sustained-trend estimate" if saturation is None else f"t={float(saturation):.5g} s"
        )
        self.summary.setText(
            f"{feasibility}  |  Peak torque {float(m['peak_body_torque_Nm']):.5g} N·m  |  "
            f"Wheel torque/speed/momentum peaks {float(m['peak_wheel_torque_Nm']):.5g} N·m / "
            f"{float(m['peak_wheel_speed_rpm']):.5g} rpm / {float(m['peak_wheel_momentum_Nms']):.5g} N·m·s  |  "
            f"Minimum margin {margin:.1%}  |  Limiting: {limit['name']} ({float(limit['margin_fraction']):.1%})  |  "
            f"Allocation rank {m['allocation_rank']}, condition {float(m['allocation_condition_number']):.3g}, redundancy {m['allocation_redundancy']}  |  "
            f"Approx. ±X/±Y/±Z envelope: {float(envelope[0][0]):.4g} / {float(envelope[1][0]):.4g} / {float(envelope[2][0]):.4g} N·m  |  "
            f"Estimated momentum saturation: {saturation_text}"
        )
        def wheel_sets(array):
            return [(array[:, i], name) for i, name in enumerate(solution.wheel_names)]

        minimum_margin = (
            np.minimum.reduce(
                (solution.torque_margin, solution.speed_margin, solution.momentum_margin)
            )
            * 100
        )
        self.adcs_plots.set_data(
            solution,
            [
                [(solution.total_required_torque_Nm[:, i], axis) for i, axis in enumerate("XYZ")],
                [(np.linalg.norm(solution.total_required_torque_Nm, axis=1), "Magnitude")],
                wheel_sets(solution.wheel_torque_Nm),
                wheel_sets(solution.wheel_speed_rpm),
                wheel_sets(solution.wheel_momentum_Nms),
                wheel_sets(minimum_margin),
            ],
        )
        self.payload_summary.setText(
            f"Usable {float(m['payload_usable_fraction']):.1%} ({float(m['payload_usable_duration_s']):.4g} s), "
            f"{m['payload_window_count']} windows; valid exposure windows {m['valid_exposure_window_count']}, "
            f"longest {float(m['longest_acquisition_window_s']):.4g} s. "
            f"PKE/PCE/stability/APE proxy: {float(m['pointing_knowledge_error_arcsec']):.3g} / "
            f"{float(m['pointing_control_error_arcsec']):.3g} / {float(m['pointing_stability_arcsec']):.3g} / "
            f"{float(m['absolute_pointing_error_proxy_arcsec']):.3g} arcsec. "
            f"Settling duty {float(m['settling_fraction']):.1%}; desaturation duty {float(m['desaturation_fraction']):.1%}. "
            "Jitter is a user-defined preliminary proxy."
        )
        self.payload_plots.set_data(
            solution,
            [
                [
                    (solution.payload_stable.astype(float), "Stable"),
                    (solution.payload_usable.astype(float), "Usable"),
                    (solution.exposure_start_valid.astype(float), "Exposure start valid"),
                ],
                [
                    (solution.off_nadir_deg, "Off-nadir [deg]"),
                    (solution.jitter_arcsec, "Jitter [arcsec]"),
                ],
            ],
        )
        self.power_summary.setText(
            f"Preliminary Power Proxy: average {float(m['average_power_W']):.4g} W, "
            f"peak {float(m['peak_power_W']):.4g} W, energy {float(m['energy_Wh']):.4g} Wh. "
            f"Payload active {float(m['payload_active_fraction']):.1%}; wheel torque/speed above 80%: "
            f"{float(m['wheel_torque_high_fraction']):.1%} / {float(m['wheel_speed_high_fraction']):.1%}."
        )
        self.power_plots.set_data(solution, [[(solution.total_power_W, "Total power")]])

    def set_results_stale(self, stale: bool) -> None:
        """Dim calculated surfaces while keeping configuration inputs editable."""
        for widget in (
            self.summary,
            self.adcs_plots,
            self.payload_summary,
            self.payload_plots,
            self.power_summary,
            self.power_plots,
        ):
            widget.setEnabled(not stale)
        if stale:
            self.wheels.update_sizing_data(None)
