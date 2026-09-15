from stk_attitude_designer.viewer.model_loader import (
    bundled_model_path,
    fallback_spacecraft,
    load_model,
)


def test_bundled_nasa_model_and_offline_fallback():
    assert bundled_model_path().is_file()
    model, warning = load_model(str(bundled_model_path()))
    assert model.n_points > 1000 and warning is None
    procedural, warning2 = load_model("")
    assert procedural.n_points > 0 and procedural.n_cells > 0 and warning2 is None
    fallback = fallback_spacecraft()
    assert fallback.n_points > 0 and fallback.n_cells > 0
