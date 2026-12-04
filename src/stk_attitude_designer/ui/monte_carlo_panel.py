"""Monte Carlo controls and distribution viewer."""

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .._compat import compat_zip as zip
from ..adcs.monte_carlo import (
    DistributionSpec,
    DistributionType,
    MonteCarloConfig,
    MonteCarloResult,
)
from . import theme
from .parameter_help import bind_parameter_help


class MonteCarloPanel(QWidget):
    run_requested = Signal(object)
    cancel_requested = Signal()
    VARIABLES = (
        "Ixx",
        "Iyy",
        "Izz",
        "initial_wheel_speed",
        "wheel_torque_capability",
        "wheel_inertia",
        "disturbance_torque",
        "settling_threshold",
        "pointing_error_terms",
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        self.runs = QComboBox()
        self.runs.addItems(["10", "50", "100", "500", "1000"])
        self.runs.setCurrentText("100")
        self.seed = QSpinBox()
        self.seed.setRange(0, 2_147_483_647)
        self.seed.setValue(12345)
        controls.addWidget(QLabel("Runs"))
        controls.addWidget(self.runs)
        controls.addWidget(QLabel("Seed"))
        controls.addWidget(self.seed)
        self.run_button = QPushButton("Run Monte Carlo")
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        controls.addWidget(self.run_button)
        controls.addWidget(self.cancel_button)
        controls.addStretch()
        layout.addLayout(controls)
        form = QFormLayout()
        self.distributions = {}
        for variable in self.VARIABLES:
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            distribution = QComboBox()
            distribution.addItems([item.value for item in DistributionType])
            spread = QDoubleSpinBox()
            spread.setRange(0, 100)
            spread.setSuffix(" %")
            spread.setValue(0)
            row_layout.addWidget(distribution)
            row_layout.addWidget(spread)
            form.addRow(variable.replace("_", " ").title(), row)
            self.distributions[variable] = (distribution, spread)
        layout.addLayout(form)
        self.status = QLabel("No Monte Carlo result.")
        layout.addWidget(self.status)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Metric", "Mean", "Median", "Std", "P5", "P50", "P95"]
        )
        layout.addWidget(self.table)
        self.figure = Figure(figsize=(6, 3), facecolor=theme.SURFACE_1, tight_layout=True)
        self.canvas = FigureCanvasQTAgg(self.figure)
        layout.addWidget(self.canvas)
        self.run_button.clicked.connect(lambda: self.run_requested.emit(self.configuration()))
        self.cancel_button.clicked.connect(self.cancel_requested)
        bind_parameter_help(self.runs, "MC01")
        bind_parameter_help(self.seed, "MC02")
        for (distribution, spread), field_id in zip(
            self.distributions.values(),
            ("MC06", "MC07", "MC08", "MC09", "MC10", "MC11", "MC12", "MC13", "MC14"),
            strict=True,
        ):
            bind_parameter_help(distribution, field_id)
            bind_parameter_help(spread, field_id)

    def configuration(self) -> MonteCarloConfig:
        uncertainties = {}
        for name, (distribution, spread) in self.distributions.items():
            kind = DistributionType(distribution.currentText())
            if kind != DistributionType.FIXED or spread.value() > 0:
                uncertainties[name] = DistributionSpec(kind, spread.value() / 100)
        return MonteCarloConfig(int(self.runs.currentText()), self.seed.value(), uncertainties)

    def set_busy(self, busy: bool):
        self.run_button.setEnabled(not busy)
        self.cancel_button.setEnabled(busy)
        self.status.setText("Monte Carlo running asynchronously…" if busy else self.status.text())

    def set_result(self, result: MonteCarloResult):
        self.set_busy(False)
        self.status.setText(
            f"PASS {result.pass_fraction:.1%}  |  WARNING {result.warning_fraction:.1%}  |  "
            f"FAIL {result.failure_fraction:.1%}  |  Torque/Speed/Momentum/Pointing exceedance "
            f"{result.exceedance_fractions['wheel_torque']:.1%} / "
            f"{result.exceedance_fractions['wheel_speed']:.1%} / "
            f"{result.exceedance_fractions['wheel_momentum']:.1%} / "
            f"{result.exceedance_fractions['pointing']:.1%}"
        )
        self.table.setRowCount(len(result.statistics))
        for row, (name, stats) in enumerate(result.statistics.items()):
            self.table.setItem(row, 0, QTableWidgetItem(name))
            for column, key in enumerate(("mean", "median", "std", "p5", "p50", "p95"), 1):
                self.table.setItem(row, column, QTableWidgetItem(f"{stats[key]:.5g}"))
        self.figure.clear()
        metrics = list(result.metrics.items())[:4]
        for index, (name, values) in enumerate(metrics, 1):
            ax = self.figure.add_subplot(2, 2, index)
            ax.hist(values[~__import__("numpy").isnan(values)], bins="auto", color=theme.ACCENT_LIGHT)
            ax.set_title(name.replace("_", " "), fontsize=8)
            theme.apply_plot_theme(self.figure, ax)
            ax.tick_params(labelsize=7)
        self.canvas.draw_idle()

    def set_error(self, message: str):
        self.set_busy(False)
        self.table.setRowCount(0)
        self.figure.clear()
        self.canvas.draw_idle()
        self.status.setText(f"Monte Carlo failed: {message}")
