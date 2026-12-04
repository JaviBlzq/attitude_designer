import numpy as np

from stk_attitude_designer.adcs.config import PowerProxyConfig
from stk_attitude_designer.adcs.power import power_proxy


def test_charge_then_eclipse():
    t = np.array([0, 3600, 7200])
    result = power_proxy(
        t,
        np.empty((3, 0)),
        np.empty((3, 0)),
        [],
        t < 0,
        t < 0,
        PowerProxyConfig(base_spacecraft_power_W=10),
        sun_dir_body=[0, 0, 1],
        eclipse_fraction=[0, 1, 1],
        solar_panel_area_m2=1,
        battery_capacity_Wh=10,
    )
    np.testing.assert_allclose(result["soc"], [1, 1, 0])
    assert result["BATTERY_SOC_LOW"]
