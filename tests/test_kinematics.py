import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from stk_attitude_designer.engine.kinematics import body_kinematics, body_rates_from_rotations
from stk_attitude_designer.engine.rotations import ypr321_to_body_to_reference


def test_constant_attitude_zero_derivatives():
    t = np.linspace(0, 10, 101)
    r = Rotation.from_quat(np.tile([0, 0, 0, 1], (len(t), 1)))
    w, a, j = body_kinematics(r, t)
    np.testing.assert_allclose(w, 0)
    np.testing.assert_allclose(a, 0)
    np.testing.assert_allclose(j, 0)


@pytest.mark.parametrize("axis", [0, 1, 2])
def test_pure_constant_axis_rate(axis):
    t = np.linspace(0, 10, 1001)
    angles = np.zeros((len(t), 3))
    angles[:, axis] = 2 * t
    r = ypr321_to_body_to_reference(angles[:, 0], angles[:, 1], angles[:, 2])
    w = body_rates_from_rotations(r, t)
    expected = np.zeros(3)
    expected[axis] = 2
    np.testing.assert_allclose(w, np.tile(expected, (len(t), 1)), atol=1e-9)


def test_combined_rotation_is_finite_and_not_euler_rates():
    t = np.linspace(0, 3, 601)
    r = ypr321_to_body_to_reference(5 * t, 7 * t, 11 * t)
    w = body_rates_from_rotations(r, t)
    assert np.all(np.isfinite(w))
    assert w.shape == (len(t), 3)
    assert not np.allclose(w[len(t) // 2], [5, 7, 11])


def test_combined_rotation_exact_analytical_formula():
    # Verify computed body rates match analytical formulation:
    # R = Rx(phi) * Ry(theta) * Rz(psi)
    # p = phidot * cos(theta) * cos(psi) + thetadot * sin(psi)
    # q = -phidot * cos(theta) * sin(psi) + thetadot * cos(psi)
    # r = phidot * sin(theta) + psidot
    t = np.linspace(0, 4, 4001)
    theta = np.deg2rad(15 * t)
    psi = np.deg2rad(8 * t)
    phidot = np.deg2rad(10)
    thetadot = np.deg2rad(15)
    psidot = np.deg2rad(8)

    p_exact = phidot * np.cos(theta) * np.cos(psi) + thetadot * np.sin(psi)
    q_exact = -phidot * np.cos(theta) * np.sin(psi) + thetadot * np.cos(psi)
    r_exact = phidot * np.sin(theta) + psidot
    exact = np.rad2deg(np.column_stack([p_exact, q_exact, r_exact]))

    r = ypr321_to_body_to_reference(10 * t, 15 * t, 8 * t)
    w = body_rates_from_rotations(r, t)
    # Interior points match within 1e-5 deg/s
    np.testing.assert_allclose(w[10:-10], exact[10:-10], atol=1e-5)
