from pathlib import Path

import pytest

from stk_attitude_designer import __version__
from stk_attitude_designer._compat import compat_zip, pairwise
from stk_attitude_designer.resources import application_root, resource_path


def test_python39_stdlib_backports_preserve_strict_behavior():
    assert list(compat_zip([1, 2], [3, 4], strict=True)) == [(1, 3), (2, 4)]
    with pytest.raises(ValueError, match="different lengths"):
        list(compat_zip([1], [2, 3], strict=True))
    assert list(pairwise([1, 2, 3])) == [(1, 2), (2, 3)]


def test_source_resources_and_version_are_release_ready():
    assert __version__ == "3.0.0"
    assert resource_path("assets", "models", "NASA_Mir.stl").is_file()
    assert resource_path("examples", "eo_pendulum_fmc.attproj.json").is_file()


def test_frozen_resource_root(monkeypatch, tmp_path):
    import sys

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert application_root() == Path(tmp_path)
