from datetime import datetime, timezone

import numpy as np
import pytest

from stk_attitude_designer.adcs.config import AnalysisFidelity
from stk_attitude_designer.domain.orbit import KeplerianOrbitDefinition, OrbitDefinition, OrbitType
from stk_attitude_designer.domain.presets import create_preset_safe_mode, create_preset_sun_pointing
from stk_attitude_designer.domain.project import MissionGeometryConfig, Project, ProjectConfig
from stk_attitude_designer.domain.sensor import SensorDefinition
from stk_attitude_designer.pipeline import solve_mission


@pytest.mark.parametrize(
    "kind,preset",
    [
        (OrbitType.J2_SECULAR, create_preset_safe_mode),
        (OrbitType.J2_NUMERICAL, create_preset_sun_pointing),
    ],
)
def test_closed_loop_mission(kind, preset):
    project = Project(
        config=ProjectConfig(duration_s=2, calculation_dt_s=0.25),
        orbit=OrbitDefinition(
            kind, datetime(2026, 1, 1, tzinfo=timezone.utc), keplerian=KeplerianOrbitDefinition()
        ),
        sensor=SensorDefinition(),
        mission_geometry=MissionGeometryConfig(True),
        maneuvers=[preset()],
    )
    project.adcs.fidelity = AnalysisFidelity.CLOSED_LOOP_AOCS
    project.adcs.disturbance.enabled = True
    project.adcs.disturbance.mode = "physics"
    result = solve_mission(project)
    assert not result.errors
    assert len(result.environment_series) == len(result.time_s)
    assert result.power_soc["soc"][0] == project.adcs.initial_soc
    assert "sun" in result.keepout
    assert np.any(result.adcs.disturbance_torque_Nm)
    np.testing.assert_array_equal(result.closed_loop.time_s, result.time_s)
