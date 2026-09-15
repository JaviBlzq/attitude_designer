import numpy as np
from scipy.spatial.transform import Rotation

from stk_attitude_designer.engine.kinematics import body_kinematics
from stk_attitude_designer.engine.rotations import (
    unwrap_quaternion_signs,
    ypr321_to_body_to_reference,
    ypr321_to_body_to_reference_quaternions,
)
from stk_attitude_designer.stk.conventions import StkConventions


def stk_q(roll=0, pitch=0, yaw=0):
    return StkConventions.to_stk_quaternions(StkConventions.from_ypr(roll, pitch, yaw))[0]


def test_identity_and_pure_axes():
    np.testing.assert_allclose(stk_q(), [0, 0, 0, 1], atol=1e-14)
    s = np.sin(np.deg2rad(5))
    c = np.cos(np.deg2rad(5))
    np.testing.assert_allclose(stk_q(10, 0, 0), [-s, 0, 0, c], atol=1e-14)
    np.testing.assert_allclose(stk_q(0, 10, 0), [0, -s, 0, c], atol=1e-14)
    np.testing.assert_allclose(stk_q(0, 0, 10), [0, 0, -s, c], atol=1e-14)


def test_combined_fixed_axis_order_and_round_trip():
    body_to_ref = StkConventions.from_ypr(30, 20, 10)
    manual = (
        Rotation.from_rotvec(np.deg2rad(30) * np.array([1, 0, 0]))
        * Rotation.from_rotvec(np.deg2rad(20) * np.array([0, 1, 0]))
        * Rotation.from_rotvec(np.deg2rad(10) * np.array([0, 0, 1]))
    )
    np.testing.assert_allclose(body_to_ref.as_matrix(), manual.as_matrix(), atol=1e-13)
    recovered = StkConventions.from_stk_quaternions(StkConventions.to_stk_quaternions(body_to_ref))
    np.testing.assert_allclose(recovered.as_matrix(), body_to_ref.as_matrix(), atol=1e-13)


def test_quaternion_normalization_and_continuity():
    q = np.array([[0, 0, 0, 2], [0, 0, 0, -3], [1, 0, 0, 1]], float)
    fixed = unwrap_quaternion_signs(q)
    np.testing.assert_allclose(np.linalg.norm(fixed, axis=1), 1)
    assert np.all(np.sum(fixed[1:] * fixed[:-1], axis=1) >= 0)


def _sequential_reference(quaternions):
    q = np.asarray(quaternions, dtype=float).copy()
    q /= np.linalg.norm(q, axis=1)[:, None]
    for index in range(1, len(q)):
        if np.dot(q[index - 1], q[index]) < 0:
            q[index] *= -1
    return q


def test_vectorized_unwrap_empty_and_single_sample():
    assert unwrap_quaternion_signs(np.empty((0, 4))).shape == (0, 4)
    single = np.array([[0.0, 0.0, 0.0, -2.0]])
    np.testing.assert_array_equal(unwrap_quaternion_signs(single), [[0, 0, 0, -1]])


def test_vectorized_unwrap_one_and_multiple_alternating_flips():
    base = Rotation.from_euler("x", np.array([0, 10, 20, 30, 40])[:, None], degrees=True).as_quat()
    for signs in ([1, 1, -1, -1, -1], [1, -1, 1, -1, 1]):
        raw = base * np.asarray(signs)[:, None]
        np.testing.assert_array_equal(unwrap_quaternion_signs(raw), _sequential_reference(raw))


def test_vectorized_unwrap_random_signs_norm_and_physical_rotation():
    rng = np.random.default_rng(9182)
    raw = Rotation.random(1000, random_state=rng).as_quat()
    raw *= rng.choice((-1.0, 1.0), size=len(raw))[:, None]
    fixed = unwrap_quaternion_signs(raw)
    np.testing.assert_allclose(fixed, _sequential_reference(raw), atol=0, rtol=0)
    np.testing.assert_allclose(np.linalg.norm(fixed, axis=1), 1, atol=2e-16)
    relative = Rotation.from_quat(raw).inv() * Rotation.from_quat(fixed)
    np.testing.assert_allclose(relative.magnitude(), 0, atol=4e-16)


def test_vectorized_unwrap_near_zero_dot_uses_existing_negative_rule():
    raw = np.array([[1, 0, 0, 0], [-1e-16, 1, 0, 0]], dtype=float)
    np.testing.assert_array_equal(unwrap_quaternion_signs(raw), _sequential_reference(raw))


def test_analytical_ypr321_matches_trusted_scipy_reference():
    special = np.array(
        [
            [0, 0, 0], [10, 0, 0], [0, 10, 0], [0, 0, 10], [30, 20, 10],
            [-45, -89.999999, 270], [720, 90, -540], [-1080, -90, 1080],
        ],
        dtype=float,
    )
    rng = np.random.default_rng(7221)
    random_angles = rng.uniform(-1440, 1440, size=(5000, 3))
    angles = np.vstack((special, random_angles))
    optimized = ypr321_to_body_to_reference(angles[:, 0], angles[:, 1], angles[:, 2])
    trusted = Rotation.from_euler("zyx", angles[:, [2, 1, 0]], degrees=True)
    error = (trusted.inv() * optimized).magnitude()
    assert np.max(error) < 9e-15


def test_analytical_quaternion_helper_is_scalar_last_and_normalized():
    roll = np.array([0.0, 15.0, -40.0])
    pitch = np.array([0.0, 80.0, -90.0])
    yaw = np.array([0.0, -20.0, 720.0])
    q = ypr321_to_body_to_reference_quaternions(roll, pitch, yaw)
    np.testing.assert_allclose(q[0], [0, 0, 0, 1], atol=0)
    np.testing.assert_allclose(np.linalg.norm(q, axis=1), 1, atol=4e-16)


def test_analytical_path_preserves_combined_axis_body_kinematics():
    time = np.linspace(0, 120, 2401)
    roll = 18 * np.sin(0.11 * time)
    pitch = 42 * np.sin(0.037 * time + 0.3)
    yaw = 75 * np.sin(0.023 * time - 0.2)
    optimized = ypr321_to_body_to_reference(roll, pitch, yaw)
    trusted = Rotation.from_euler("zyx", np.column_stack((yaw, pitch, roll)), degrees=True)
    optimized_rate, optimized_accel, _ = body_kinematics(optimized, time)
    trusted_rate, trusted_accel, _ = body_kinematics(trusted, time)
    np.testing.assert_allclose(optimized_rate, trusted_rate, atol=2e-12, rtol=2e-12)
    np.testing.assert_allclose(optimized_accel, trusted_accel, atol=6e-11, rtol=6e-11)
