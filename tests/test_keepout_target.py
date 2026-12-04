from types import SimpleNamespace

import numpy as np

from stk_attitude_designer.geometry.keepout import evaluate_keepout_cones
from stk_attitude_designer.pointing import GeodeticTargetPointingLaw, SunPointingLaw


def test_keepout_limb():
    earth = evaluate_keepout_cones(
        [0], [1, 0, 0], {"Earth": [0, 1, 0]}, {"Earth": 15}, earth_angular_radius_deg=80
    )["Earth"]
    assert earth["minimum_margin_deg"] == -5
    assert earth["violation_intervals"] == [(0, 0)]


def test_pointing_axes():
    orbit = SimpleNamespace(
        time_s=[0], r_ecef_m=np.array([[7000000, 0, 0]]), r_ecef_to_vvlh=np.eye(3)[None]
    )
    target = GeodeticTargetPointingLaw(0, 0, reference_vvlh=(0, 1, 0), clock_angle_deg=90)
    rotation = target.evaluate(orbit)[0]
    np.testing.assert_allclose(rotation[:, 2], [-1, 0, 0])
    np.testing.assert_allclose(rotation[:, 0], [0, 0, -1], atol=1e-14)
    np.testing.assert_allclose(SunPointingLaw([0, 1, 0]).evaluate(orbit)[0, :, 2], [0, 1, 0])
