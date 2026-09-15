import importlib.util

import pytest


@pytest.mark.stk
def test_stk_api_availability_marker():
    if importlib.util.find_spec("agi") is None:
        pytest.skip("STK Python API is not installed; core .a parser/writer tests cover export")
