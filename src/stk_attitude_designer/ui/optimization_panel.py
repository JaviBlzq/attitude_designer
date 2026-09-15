"""Bounded maneuver optimization controls and result display."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QFormLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..adcs.optimization import OptimizationObjective, OptimizationResult
from .parameter_help import bind_parameter_help


class OptimizationPanel(QWidget):
    run_requested = Signal(object)
    apply_requested = Signal()
    cancel_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.objective = QComboBox()
        self.objective.addItems([objective.value for objective in OptimizationObjective])
        form.addRow("Objective", self.objective)
        layout.addLayout(form)
        assumptions = QLabel(
            "Uses enabled body rate/acceleration/jerk limits and current wheel torque, "
            "speed, and momentum limits."
        )
        assumptions.setWordWrap(True)
        layout.addWidget(assumptions)
        self.run_button = QPushButton("Run Optimization")
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        self.apply_button = QPushButton("Apply Optimized Result")
        self.apply_button.setEnabled(False)
        layout.addWidget(self.run_button)
        layout.addWidget(self.cancel_button)
        layout.addWidget(self.apply_button)
        self.result_label = QLabel("No optimization result.")
        self.result_label.setWordWrap(True)
        layout.addWidget(self.result_label)
        layout.addStretch()
        self.run_button.clicked.connect(
            lambda: self.run_requested.emit(OptimizationObjective(self.objective.currentText()))
        )
        self.cancel_button.clicked.connect(self.cancel_requested)
        self.apply_button.clicked.connect(self.apply_requested)
        bind_parameter_help(self.objective, "OP01")

    def set_busy(self, busy: bool):
        self.run_button.setEnabled(not busy)
        self.cancel_button.setEnabled(busy)
        if busy:
            self.apply_button.setEnabled(False)
            self.result_label.setText("Optimization running asynchronously…")

    def set_result(self, result: OptimizationResult):
        self.set_busy(False)
        self.apply_button.setEnabled(result.feasible)
        self.result_label.setText(
            f"{result.parameter_name}: {result.before_value:.6g} → {result.optimized_value:.6g}\n"
            f"Limiting constraint: {result.limiting_constraint}\n"
            f"Margin: {result.margin_fraction:.2%}\nEvaluations: {result.evaluations}"
        )

    def set_error(self, message: str):
        self.set_busy(False)
        self.apply_button.setEnabled(False)
        self.result_label.setText(f"Optimization failed: {message}")
