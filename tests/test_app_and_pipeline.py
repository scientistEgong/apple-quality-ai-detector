"""End-to-end verification tests for themes, Grad-CAM, model loading, API, and Streamlit UI."""

from __future__ import annotations

import asyncio
from io import BytesIO
from pathlib import Path

import numpy as np
import pytest
from fastapi import HTTPException, UploadFile
from PIL import Image

from api.main import app as fastapi_app
from api.routes import (
    available_models as api_available_models,
)
from api.routes import (
    generate_gradcam as api_generate_gradcam,
)
from api.routes import (
    health_check as api_health_check,
)
from api.routes import (
    predict as api_predict,
)
from api.routes import (
    predict_combined as api_predict_combined,
)
from app.theme import generate_theme_css, get_available_themes, get_theme
from src.config import AVAILABLE_THEMES, DEFAULT_THEME, MODELS
from src.gradcam import find_last_conv_layer, generate_heatmap, overlay_heatmap
from src.predict import (
    compare_models,
    get_available_model_names,
    load_model,
    predict_with_gradcam,
)
from src.preprocess import get_model_input_spec, prepare_image_for_model

TEST_IMAGE_PATH = Path("test_images/apple.png")


def test_themes_match_config_and_generate_complete_css() -> None:
    themes = get_available_themes()
    assert DEFAULT_THEME in themes
    for configured in AVAILABLE_THEMES:
        assert configured in themes
        theme = get_theme(configured)
        assert theme["mode"] == "dark"
        css = generate_theme_css(theme)
        for required_selector in (
            ".stApp",
            ".hero-container",
            ".card",
            ".result-fresh",
            ".result-formalin",
            ".probability-container",
            ".badge-high",
            ".image-frame",
            ".success-strip",
            ".status-chip",
        ):
            assert required_selector in css

    fallback = get_theme("NonExistentTheme")
    assert fallback == get_theme(DEFAULT_THEME)


def test_all_registered_models_load_and_compare() -> None:
    available = get_available_model_names()
    assert set(available) == set(MODELS.keys())

    img = Image.open(TEST_IMAGE_PATH).convert("RGB")
    results = compare_models(img, available)
    assert set(results.keys()) == set(MODELS.keys())

    for name, res in results.items():
        assert "error" not in res, f"Model {name} failed: {res}"
        assert res["predicted_class"] in ("Fresh", "Formalin-mixed")
        assert 0.0 <= res["confidence"] <= 1.0
        probs = res["probabilities"]
        assert pytest.approx(sum(probs.values()), abs=1e-4) == 1.0


def test_preprocessing_specs_for_all_models() -> None:
    for name in MODELS:
        model = load_model(name)
        size, needs_norm = get_model_input_spec(model)
        if name in ("Best Apple CNN", "Apple Formalin Classifier"):
            assert size == (128, 128)
            assert needs_norm is True
        else:
            assert size == (224, 224)
            assert needs_norm is False


def test_gradcam_non_zero_across_all_models_and_validates_class_index() -> None:
    img = Image.open(TEST_IMAGE_PATH).convert("RGB")

    for name in MODELS:
        model = load_model(name)
        layer_name = find_last_conv_layer(model)
        assert isinstance(layer_name, str) and layer_name

        _res, overlay = predict_with_gradcam(img, name)
        assert overlay.size == img.size
        assert overlay.mode == "RGB"

        x = prepare_image_for_model(img, model)
        for cls_idx in (0, 1):
            hm = generate_heatmap(model, x, class_index=cls_idx)
            assert hm.ndim == 2
            assert float(np.max(hm)) > 0.0, f"Zero heatmap for {name} class {cls_idx}"
            assert float(np.min(hm)) >= 0.0
            assert float(np.max(hm)) <= 1.0

        blended = overlay_heatmap(img, hm)
        assert blended.size == img.size

        with pytest.raises(ValueError):
            generate_heatmap(model, x, class_index=5)


def test_fastapi_routes_and_schema() -> None:
    schema = fastapi_app.openapi()
    assert "/api/v1/health" in schema["paths"]
    assert "/api/v1/models" in schema["paths"]
    assert "/api/v1/predict" in schema["paths"]
    assert "/api/v1/predict/combined" in schema["paths"]
    assert "/api/v1/gradcam" in schema["paths"]

    img_bytes = TEST_IMAGE_PATH.read_bytes()

    async def _exercise() -> None:
        health = await api_health_check()
        assert health.status == "healthy"
        assert health.models_loaded == len(MODELS)

        models_resp = await api_available_models()
        assert len(models_resp) == len(MODELS)
        assert all(item.available for item in models_resp)

        pred_file = UploadFile(file=BytesIO(img_bytes), filename="apple.png")
        pred_resp = await api_predict(file=pred_file, model_name="Best Apple CNN")
        assert pred_resp.model == "Best Apple CNN"
        assert pred_resp.prediction in ("Fresh", "Formalin-mixed")

        comb_file = UploadFile(file=BytesIO(img_bytes), filename="apple.png")
        comb_resp = await api_predict_combined(file=comb_file)
        assert comb_resp.models_evaluated == len(MODELS)
        assert comb_resp.all_predictions is not None
        assert len(comb_resp.all_predictions) == len(MODELS)

        gcam_file = UploadFile(file=BytesIO(img_bytes), filename="apple.png")
        gcam_resp = await api_generate_gradcam(file=gcam_file, model_name="Custom CNN")
        assert gcam_resp.media_type == "image/png"

        bad_file = UploadFile(file=BytesIO(img_bytes), filename="apple.png")
        with pytest.raises(HTTPException) as exc_info:
            await api_generate_gradcam(
                file=bad_file, model_name="Custom CNN", class_index=99
            )
        assert exc_info.value.status_code == 400

    asyncio.run(_exercise())


def test_streamlit_app_smoke() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file("app/streamlit_app.py", default_timeout=60)
    at.run()
    assert not at.exception

    # Sidebar selectboxes: [0] Active model, [1] Theme
    assert len(at.sidebar.selectbox) >= 2
    model_box = at.sidebar.selectbox[0]
    assert set(model_box.options) == set(MODELS.keys())

    # Switch active model across all registered models
    for name in MODELS:
        model_box.set_value(name).run()
        assert not at.exception

    # Switch across all configured dark themes and verify no errors
    theme_box = at.sidebar.selectbox[1]
    assert set(theme_box.options) == set(AVAILABLE_THEMES)
    for theme_name in AVAILABLE_THEMES:
        theme_box.set_value(theme_name).run()
        assert not at.exception

    # Navigate across all pages
    nav = at.sidebar.radio[0]
    for page_label in (
        "🔍 Apple Quality Detection",
        "📚 Safety & Quality Guide",
        "📈 Model Performance",
        "ℹ️ About",
    ):
        nav.set_value(page_label).run()
        assert not at.exception
