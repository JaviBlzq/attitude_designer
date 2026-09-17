"""Phase 7 orbit, sensor, and FMC editor behavior."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from stk_attitude_designer.domain.fmc import FMCMode
from stk_attitude_designer.domain.orbit import OrbitType
from stk_attitude_designer.domain.project import Project
from stk_attitude_designer.domain.sensor import SensorGeometryType
from stk_attitude_designer.ui.fmc_panel import FMCPanel
from stk_attitude_designer.ui.orbit_panel import OrbitPanel, validate_tle_lines
from stk_attitude_designer.ui.sensor_panel import SensorPanel

TLE1 = "1 00005U 58002B   00179.78495062  .00000023  00000-0  28098-4 0  4753"
TLE2 = "2 00005  34.2682 348.7242 1859667 331.7664  19.3264 10.82419157413667"


def test_tle_validation_reports_checksum_and_catalog_errors():
    assert validate_tle_lines(TLE1, TLE2) == (True, "Valid TLE")
    invalid = TLE2[:-1] + ("0" if TLE2[-1] != "0" else "1")
    assert validate_tle_lines(TLE1, invalid) == (False, "Line 2 checksum mismatch")


@pytest.mark.gui
def test_orbit_panel_switches_sources_applies_preset_and_guardrails(qtbot):
    panel = OrbitPanel()
    qtbot.addWidget(panel)
    panel.preset.setCurrentText("ISS Orbit (410 km, 51.6°)")
    assert panel.keplerian_radio.isChecked()
    assert panel.inclination.value() == pytest.approx(51.6)
    project = Project()
    panel.apply(project)
    assert project.orbit.orbit_type == OrbitType.KEPLERIAN
    assert project.orbit.keplerian.semi_major_axis_m / 1000.0 == pytest.approx(6788.137)
    panel.tle_radio.setChecked(True)
    panel.tle_line1.setText(TLE1)
    panel.tle_line2.setText(TLE2)
    assert panel.validate()[0]
    panel.apply(project)
    assert project.orbit.orbit_type == OrbitType.TLE


@pytest.mark.gui
def test_sensor_panel_type_and_mounting_round_trip(qtbot):
    panel = SensorPanel()
    qtbot.addWidget(panel)
    panel.conical_radio.setChecked(True)
    panel.cone_half_angle.setValue(7.5)
    panel.yaw.setValue(2.0)
    panel.offset_x.setValue(0.25)
    project = Project()
    panel.apply(project)
    assert project.sensor.sensor_type == SensorGeometryType.CONICAL
    assert project.sensor.cone_half_angle_deg == pytest.approx(7.5)
    assert project.sensor.mount_yaw_deg == pytest.approx(2.0)
    assert project.sensor.mount_offset_m[0] == pytest.approx(0.25)


@pytest.mark.gui
def test_fmc_requested_value_is_distinct_from_smax_recommendation(qtbot):
    panel = FMCPanel()
    qtbot.addWidget(panel)
    panel.slowdown_slider.setValue(70)
    panel.set_s_max(0.745)
    assert panel.slowdown_spin.value() == pytest.approx(0.70)
    assert "74.5%" in panel.s_max_label.text()
    panel.apply_s_max.click()
    assert panel.slowdown_spin.value() == pytest.approx(0.745, abs=0.005)
    panel.ground_lock_radio.setChecked(True)
    project = Project()
    panel.apply(project)
    assert project.fmc.mode == FMCMode.GROUND_LOCK
    assert project.fmc.target_slowdown == 1.0
    assert "Stationary" in panel.speed_fraction_label.text()
