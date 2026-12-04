import numpy as np

from stk_attitude_designer.adcs.config import DesaturationConfig
from stk_attitude_designer.adcs.rigid_body import required_body_torque
from stk_attitude_designer.adcs.validation import actuator_events
from stk_attitude_designer.adcs.wheel import ReactionWheel
from stk_attitude_designer.adcs.wheel_dynamics import integrate_wheel_states


def test_midstep_unload():
    wheel = ReactionWheel("w", [1, 0, 0], max_momentum_Nms=1)
    cfg = DesaturationConfig(True, 0.8, 0.3, 0.2, 0.1, 10)
    h, _, active, unload = integrate_wheel_states([0, 1], np.ones((2, 1)), [wheel], cfg)
    np.testing.assert_allclose([h[-1, 0], unload[-1, 0]], [0.98, -0.02])
    assert active[-1]


def test_wheel_coupling_and_band_crossing():
    torque = required_body_torque(np.eye(3), [[0, 0, 180]], [[0, 0, 0]], [1, 0, 0])
    np.testing.assert_allclose(torque, [[0, np.pi, 0]])
    zeros = np.zeros((2, 1))
    wheel = ReactionWheel("w", [1, 0, 0], minimum_speed_rpm=1)
    events, _ = actuator_events([0, 4], zeros, zeros, np.array([[2], [-2]]), [wheel], 0.1, False)
    assert events[0].time_s == 1


def test_threshold_during_torque_ramp():
    wheel = ReactionWheel("w", [1, 0, 0], max_momentum_Nms=1)
    cfg = DesaturationConfig(True, 0.81, 0.3, 0.2, 1, 10)
    h, _, _, unload = integrate_wheel_states([0, 1], np.array([[0.0], [2.0]]), [wheel], cfg)
    np.testing.assert_allclose([h[-1, 0], unload[-1, 0]], [0.98, -0.02])
