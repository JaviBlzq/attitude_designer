from dataclasses import replace

import numpy as np

from stk_attitude_designer.adcs.disturbance import (
    SOLAR_PRESSURE_PA,
    DisturbanceConfig,
    compute_physics_disturbance_torques,
    disturbance_torque,
)
from stk_attitude_designer.environment import SpaceEnvironmentSample
from stk_attitude_designer.geometry.wgs84 import WGS84_MU


def test_disturbance_torques_and_eclipse_in_body_axes():
    env = SpaceEnvironmentSample(
        np.array([1.0, 0, 0]),
        0.5,
        0.0,
        np.array([0.0, 0, 2e-5]),
        np.array([0.0, 0, 2e-5]),
        1e-12,
        np.array([0.0, 7000.0, 0]),
    )
    config = DisturbanceConfig(
        enabled=True,
        mode="physics",
        cd=2,
        cr=1.5,
        area_m2=2,
        residual_dipole_Am2=[1, 0, 0],
        cp_offset_m=[0, 0, 0.3],
    )
    rotation = np.array([[0.0, -1, 0], [1.0, 0, 0], [0.0, 0, 1]])
    inertia = np.diag([2.0, 4.0, 5.0])
    radius = 7e6
    r = np.array([radius, radius, 0]) / np.sqrt(2)
    gravity_z = -3 * WGS84_MU / radius**3
    drag_y = 0.3 * 0.5 * 1e-12 * 2 * 2 * 7000**2
    srp_x = 0.3 * SOLAR_PRESSURE_PA * 1.5 * 2 * 0.5
    expected = [srp_x, drag_y - 2e-5, gravity_z]
    np.testing.assert_allclose(
        compute_physics_disturbance_torques(config, env, r, rotation, inertia),
        expected,
    )
    np.testing.assert_allclose(
        compute_physics_disturbance_torques(
            config,
            replace(env, shadow_fraction=0),
            r,
            rotation,
            inertia,
        ),
        [0, *expected[1:]],
    )
    np.testing.assert_array_equal(
        compute_physics_disturbance_torques(
            replace(config, enabled=False), env, r, rotation, inertia
        ),
        np.zeros(3),
    )


def test_legacy_positional_manual_inputs():
    config = DisturbanceConfig(True, [1, 0, 0], [0, 2, 0], 4, 0)
    np.testing.assert_allclose(
        disturbance_torque(np.array([0.0, 1.0]), config),
        [[1, 0, 0], [1, 2, 0]],
    )
