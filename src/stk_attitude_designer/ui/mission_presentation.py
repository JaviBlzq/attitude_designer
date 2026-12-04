"""Pure formatting adapter for :class:`MissionSolution` GUI consumers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np

from ..domain.fmc import GeometryFeasibility
from ..domain.mission import MissionSolution
from . import theme


@dataclass(frozen=True)
class StatusBadge:
    """Text and palette for one tri-state feasibility result."""

    text: str
    color: str


_BADGE_COLORS = {
    GeometryFeasibility.PASS: theme.VALID_BORDER,
    GeometryFeasibility.WARNING: theme.WARNING_BORDER,
    GeometryFeasibility.FAIL: theme.ERROR_BORDER,
    None: theme.TEXT_MUTED,
}


class MissionPresentationModel:
    """Format already-computed mission values without evaluating any physics."""

    def __init__(self, solution: MissionSolution):
        self.solution = solution
        self._metrics = dict(solution.summary_metrics)

    @staticmethod
    def accepts(
        solution: Optional[MissionSolution], revision_id: object, request_id: object = None
    ) -> bool:
        return solution is not None and solution.belongs_to(revision_id, request_id)

    @staticmethod
    def _number(value: object) -> Optional[float]:
        try:
            result = float(value)
        except (TypeError, ValueError):
            return None
        return result if np.isfinite(result) else None

    def _speed(self, key: str) -> str:
        value = self._number(self._metrics.get(key))
        return "—" if value is None else f"{value / 1000.0:.2f} km/s"

    @property
    def nominal_ground_speed_str(self) -> str:
        return self._speed("nominal_ground_speed_m_s")

    @property
    def nominal_speed_str(self) -> str:
        return self.nominal_ground_speed_str

    @property
    def desired_ground_speed_str(self) -> str:
        return self._speed("desired_ground_speed_m_s")

    @property
    def desired_speed_str(self) -> str:
        return self.desired_ground_speed_str

    @property
    def achieved_ground_speed_str(self) -> str:
        return self._speed("achieved_ground_speed_m_s")

    @property
    def achieved_speed_str(self) -> str:
        return self.achieved_ground_speed_str

    @property
    def residual_speed_str(self) -> str:
        value = self._number(self._metrics.get("residual_ground_speed_m_s"))
        if value is None:
            return "—"
        return "< 0.001 m/s" if abs(value) < 0.001 else f"{value:.3f} m/s"

    @property
    def residual_str(self) -> str:
        return self.residual_speed_str

    def _percent(self, key: str) -> str:
        value = self._number(self._metrics.get(key))
        return "—" if value is None else f"{100.0 * value:.1f}%"

    @property
    def slowdown_requested_str(self) -> str:
        return self._percent("requested_s")

    @property
    def slowdown_achieved_str(self) -> str:
        return self._percent("achieved_s")

    @property
    def swath_width_str(self) -> str:
        value = self._number(self._metrics.get("swath_width_km"))
        return "—" if value is None else f"{value:.2f} km"

    @property
    def along_track_length_str(self) -> str:
        value = self._number(self._metrics.get("along_track_length_km"))
        return "—" if value is None else f"{value:.2f} km"

    @property
    def limiting_constraint_str(self) -> str:
        item = self._metrics.get("limiting_constraint")
        if not isinstance(item, dict) or not item:
            return "—"
        name = str(item.get("name") or item.get("category") or "Constraint")
        wheel = str(item.get("wheel") or "").strip()
        if wheel and wheel not in name:
            name = f"{wheel} {name}"
        peak = self._number(item.get("peak_value"))
        limit = self._number(item.get("limit"))
        margin = self._number(item.get("margin_fraction"))
        details = ""
        if peak is not None and limit is not None:
            details = f" ({peak:.3f} / {limit:.3f}"
            if margin is not None:
                details += f" — {margin:.1%} Margin"
            details += ")"
        return name + details

    @staticmethod
    def _badge(status: Optional[GeometryFeasibility]) -> StatusBadge:
        return StatusBadge(status.value if status is not None else "N/A", _BADGE_COLORS[status])

    @property
    def tri_state_badges(self) -> tuple[StatusBadge, StatusBadge, StatusBadge]:
        return (
            self._badge(self.solution.geometry_status),
            self._badge(self.solution.adcs_status),
            self._badge(self.solution.fmc_status),
        )

    @property
    def overall_badge(self) -> StatusBadge:
        statuses = (
            self.solution.geometry_status,
            self.solution.adcs_status,
            self.solution.fmc_status,
        )
        if GeometryFeasibility.FAIL in statuses:
            return StatusBadge("ADCS LIMIT EXCEEDED", _BADGE_COLORS[GeometryFeasibility.FAIL])
        if GeometryFeasibility.WARNING in statuses:
            return StatusBadge("MARGIN WARNING", _BADGE_COLORS[GeometryFeasibility.WARNING])
        if statuses == (GeometryFeasibility.PASS,) * 3:
            return StatusBadge("ALL PASS", _BADGE_COLORS[GeometryFeasibility.PASS])
        return StatusBadge("N/A", _BADGE_COLORS[None])
