"""Analytical wheel-axis allocation and independent rotor torque limits."""

from __future__ import annotations

from copy import deepcopy

import numpy as np
import pytest

from stk_attitude_designer.adcs.allocation import (
    allocate_wheel_torque,
    allocation_matrix,
    prepare_wheel_allocation,
    wheel_configuration_metrics,
)
from stk_attitude_designer.adcs.config import AdcsConfig
from stk_attitude_designer.adcs.wheel_config import (
    WheelGeometry,
    custom_wheels,
    orthogonal_three_wheels,
    pyramid_four_wheels,
    tetrahedral_four_wheels,
)


def test_orthogonal_axes_sign_and_six_authorities():
    wheels = orthogonal_three_wheels()
    for wheel, limit in zip(wheels, [0.1, 0.2, 0.3]):
        wheel.max_torque_Nm = limit
    matrix, _ = allocation_matrix(wheels)
    np.testing.assert_array_equal(matrix, np.eye(3))
    requested = np.array([[0.1, 0.2, 0.3]])
    allocated, _ = allocate_wheel_torque(requested, wheels)
    np.testing.assert_allclose(allocated, -requested, atol=1e-15)
    metrics = wheel_configuration_metrics(wheels)
    np.testing.assert_allclose(
        metrics["body_torque_authority_Nm"], [[0.1, 0.1], [0.2, 0.2], [0.3, 0.3]]
    )
    assert metrics["rank"] == 3 and metrics["active_wheel_count"] == 3
    assert metrics["condition_number"] == pytest.approx(1)


@pytest.mark.parametrize("factory", [pyramid_four_wheels, tetrahedral_four_wheels])
def test_symmetric_four_wheel_analytical_allocation_and_authority(factory):
    wheels = factory()
    matrix, _ = allocation_matrix(wheels)
    np.testing.assert_allclose(np.linalg.norm(matrix, axis=0), 1, atol=1e-15)
    np.testing.assert_allclose(matrix @ matrix.T, (4 / 3) * np.eye(3), atol=2e-11)
    requested = np.array([[0.02, -0.03, 0.04]])
    allocated, _ = allocate_wheel_torque(requested, wheels)
    np.testing.assert_allclose(allocated, -0.75 * requested @ matrix, atol=1e-12)
    np.testing.assert_allclose(-allocated @ matrix.T, requested, atol=1e-14)
    authority = wheel_configuration_metrics(wheels)["body_torque_authority_Nm"]
    np.testing.assert_allclose(authority, np.full((3, 2), 4 * 0.08 / np.sqrt(3)), atol=1e-11)
    # A pure-axis command at the bound uses all four scalar rotor capabilities.
    for axis in range(3):
        demand = np.eye(3)[axis : axis + 1] * authority[axis][0]
        torque, _ = allocate_wheel_torque(demand, wheels)
        np.testing.assert_allclose(np.abs(torque), 0.08, atol=1e-11)


def test_tetrahedral_signed_axes_are_documented():
    matrix, _ = allocation_matrix(tetrahedral_four_wheels())
    np.testing.assert_allclose(
        matrix.T, np.array([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]]) / np.sqrt(3)
    )
    np.testing.assert_allclose(matrix.sum(axis=1), 0, atol=1e-15)


def test_pyramid_cant_rebuild_preserves_hardware_and_failure_and_persists():
    config = AdcsConfig()
    config.set_wheel_geometry(WheelGeometry.PYRAMID)
    config.wheels[0].enabled = False
    config.wheels[1].initial_speed_rpm = 123
    config.wheels[1].max_torque_Nm = 0.007
    before = wheel_configuration_metrics(config.wheels)
    config.set_pyramid_cant_angle(30)
    after = wheel_configuration_metrics(config.wheels)
    assert not config.wheels[0].enabled
    assert config.wheels[1].initial_speed_rpm == 123
    assert config.wheels[1].max_torque_Nm == 0.007
    assert after["rank"] == 3
    assert before["condition_number"] != after["condition_number"]
    assert before["body_torque_authority_Nm"] != after["body_torque_authority_Nm"]
    np.testing.assert_allclose([w.unit_axis[2] for w in config.wheels], np.cos(np.pi / 6))
    loaded = AdcsConfig.from_dict(config.to_dict())
    assert loaded.wheel_geometry == WheelGeometry.PYRAMID
    assert loaded.pyramid_cant_angle_deg == 30
    loaded.pyramid_cant_angle_deg = 45
    np.testing.assert_allclose([w.unit_axis[2] for w in loaded.wheels], np.sqrt(0.5))
    loaded.set_pyramid_cant_angle(30)
    np.testing.assert_allclose(
        allocation_matrix(loaded.wheels)[0], allocation_matrix(config.wheels)[0]
    )


def test_custom_six_wheels_and_mutated_axes_recompute_allocation():
    wheels = custom_wheels([[2, 0, 0], [0, 3, 0], [0, 0, 4], [1, 1, 0], [0, 1, 1], [1, 0, 1]])
    old = prepare_wheel_allocation(wheels)
    wheels[0].axis[:] = [1, 2, 0]
    matrix, _ = allocation_matrix(wheels)
    np.testing.assert_allclose(matrix[:, 0], [1 / np.sqrt(5), 2 / np.sqrt(5), 0])
    with pytest.raises(ValueError, match="does not match"):
        allocate_wheel_torque(np.zeros((1, 3)), wheels, prepared=old)
    allocated, _ = allocate_wheel_torque(np.array([[0.1, 0.2, 0.3]]), wheels)
    np.testing.assert_allclose(-allocated @ matrix.T, [[0.1, 0.2, 0.3]], atol=1e-14)


def test_failure_reallocation_and_rank_loss():
    wheels = tetrahedral_four_wheels()
    request = np.array([[0.01, 0.02, 0.03]])
    original, _ = allocate_wheel_torque(request, wheels)
    wheels[0].enabled = False
    torque, diagnostics = allocate_wheel_torque(request, wheels)
    matrix, indices = allocation_matrix(wheels)
    assert matrix.shape == (3, 3) and diagnostics.rank == 3
    np.testing.assert_allclose(-torque[:, indices] @ matrix.T, request, atol=1e-14)
    assert torque[0, 0] == 0 and not np.allclose(original, torque)
    wheels[1].enabled = False
    metrics = wheel_configuration_metrics(wheels)
    assert not metrics["controllable"] and metrics["rank"] == 2
    assert np.isinf(metrics["condition_number"])


def test_pure_axis_authority_is_not_zonotope_support():
    wheels = custom_wheels([[1, 0, 0], [1, 1, 0], [0, 0, 1]])
    _, diagnostic = allocate_wheel_torque(np.zeros((1, 3)), wheels)
    metrics = wheel_configuration_metrics(wheels)
    # Y-producing wheel must stay at zero for pure X. Its X projection is not
    # additional pure X authority because that would introduce an unwanted Y.
    assert metrics["body_torque_authority_Nm"][0][0] == pytest.approx(0.08)
    assert diagnostic.axis_torque_envelope_Nm[0, 0] > 0.08
    previous = deepcopy(metrics)
    wheels[0].max_torque_Nm = 0.04
    assert (
        wheel_configuration_metrics(wheels)["body_torque_authority_Nm"]
        != previous["body_torque_authority_Nm"]
    )


@pytest.mark.parametrize(
    "axes",
    [
        [[1, 0, 0], [0, 1, 0]],
        [[0, 0, 0], [0, 1, 0], [0, 0, 1]],
        [[np.nan, 0, 0], [0, 1, 0], [0, 0, 1]],
    ],
)
def test_invalid_custom_configuration(axes):
    with pytest.raises(ValueError):
        custom_wheels(axes)
