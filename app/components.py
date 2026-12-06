"""
===============================================================================
AppleGuard AI — Reusable Streamlit Components
===============================================================================

Combines layout/presentation components with backend-integrated workflow
components (prediction, Grad-CAM, reporting, history, and model comparison).
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pandas as pd
import streamlit as st
from PIL import Image

from app.styles import (
    render_confidence_badge,
    render_footer,
    render_probability_bar,
    render_status_chip,
)
from src.config import (
    CLASS_NAMES,
    ENABLE_GRADCAM,
    HERO_IMAGE_PATH,
    MODEL_METADATA,
    MODELS,
    UPLOAD_PLACEHOLDER_PATH,
)
from src.gradcam import GradCAM
from src.helpers import format_datetime
from src.predict import compare_models, load_model
from src.preprocess import prepare_image_for_model
from src.report_generator import generate_complete_report

# =============================================================================
# APPLICATION HEADER
# =============================================================================


def render_app_header() -> None:
    """Render the AppleGuard AI hero header."""

    if HERO_IMAGE_PATH.exists():
        st.image(str(HERO_IMAGE_PATH), width="stretch")

    st.markdown(
        """
        <div class="hero-container">
            <div class="hero-title">🍎 AppleGuard AI</div>
            <div class="hero-subtitle">
                AI-powered apple quality screening using deep learning,
                computer vision, and Grad-CAM explainability.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# =============================================================================
# SIDEBAR PANEL
# =============================================================================


def render_sidebar_panel() -> None:
    """Render the sidebar system status / about panel."""

    st.sidebar.markdown("---")
    st.sidebar.subheader("🖥️ System Status")

    st.sidebar.markdown(
        render_status_chip("Model Ready", "ready"),
        unsafe_allow_html=True,
    )

    st.sidebar.markdown(
        render_status_chip(
            "Grad-CAM Ready" if ENABLE_GRADCAM else "Grad-CAM Disabled",
            "ready" if ENABLE_GRADCAM else "warning",
        ),
        unsafe_allow_html=True,
    )

    st.sidebar.markdown("---")

    st.sidebar.markdown("### ℹ️ About AppleGuard")

    st.sidebar.write(
        "AppleGuard AI is a computer vision system for detecting fresh apples "
        "and potentially formalin-treated apples using deep learning and explainable AI."
    )


# =============================================================================
# PREDICTION HISTORY (SIDEBAR)
# =============================================================================


def _append_to_history(image_name: str, prediction_result: dict[str, Any]) -> None:
    """Append a prediction result to the in-session history."""

    if "appleguard_history" not in st.session_state:
        st.session_state.appleguard_history = []

    st.session_state.appleguard_history.insert(
        0,
        {
            "image_name": image_name,
            "predicted_class": prediction_result.get("predicted_class", "Unknown"),
            "confidence": prediction_result.get("confidence_percentage", "Unknown"),
            "model_name": prediction_result.get("model_name", "Unknown"),
            "timestamp": format_datetime(),
        },
    )

    # Keep the last 20 entries only
    st.session_state.appleguard_history = st.session_state.appleguard_history[:20]


def render_history_sidebar() -> None:
    """Render recent prediction history in the sidebar."""

    st.sidebar.markdown("---")
    st.sidebar.markdown("### 🕘 Recent Predictions")

    history = st.session_state.get("appleguard_history", [])

    if not history:
        st.sidebar.caption("No predictions yet this session.")
        return

    for entry in history[:5]:
        icon = "🍏" if entry["predicted_class"].lower() == "fresh" else "🚨"
        st.sidebar.markdown(
            f"{icon} **{entry['image_name']}** — {entry['predicted_class']} "
            f"({entry['confidence']})"
        )

    if st.sidebar.button("Clear history", width="stretch"):
        st.session_state.appleguard_history = []
        st.rerun()


# =============================================================================
# IMAGE UPLOAD SECTION
# =============================================================================


def render_upload_section():
    """Render the upload area with a custom placeholder image."""

    if UPLOAD_PLACEHOLDER_PATH.exists():
        st.image(str(UPLOAD_PLACEHOLDER_PATH), width="stretch")

    st.markdown("### 📤 Upload Apple Image")

    return st.file_uploader(
        "Choose an apple image",
        type=["jpg", "jpeg", "png"],
        label_visibility="collapsed",
    )


# =============================================================================
# IMAGE PREVIEW
# =============================================================================


def render_image_preview(image, caption: str = "Uploaded Image") -> None:
    """Render a professionally framed image preview."""

    st.markdown(
        f"""
        <div class="image-frame">
            <div class="image-frame-title">{caption}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.image(image, width="stretch")


# =============================================================================
# PREDICTION RESULT CARD
# =============================================================================


def render_prediction_card(prediction: dict) -> None:
    """Render the main prediction result card."""

    predicted_class = prediction.get("predicted_class", "Unknown")
    confidence = prediction.get("confidence", 0.0)
    confidence_percentage = prediction.get("confidence_percentage", "0.00%")

    if predicted_class.lower() == "fresh":
        card_class = "result-fresh"
        title = "🍏 Fresh Apple Detected"
        description = (
            "The model predicts that this apple appears fresh and suitable for consumption."
        )
    else:
        card_class = "result-formalin"
        title = "🚨 Formalin-Mixed Apple Detected"
        description = (
            "The model detected visual patterns associated with potentially "
            "formalin-treated apples. Additional inspection is recommended."
        )

    st.markdown(
        f"""
        <div class="{card_class}">
            <h3>{title}</h3>
            <p>{description}</p>
            <p><b>Confidence:</b> {confidence_percentage}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        render_confidence_badge(confidence),
        unsafe_allow_html=True,
    )


# =============================================================================
# METRICS DASHBOARD
# =============================================================================


def render_metrics_dashboard(prediction: dict) -> None:
    """Render prediction metrics in a dashboard layout."""

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Prediction", prediction.get("predicted_class", "Unknown"))

    with col2:
        st.metric("Confidence", prediction.get("confidence_percentage", "0.00%"))

    with col3:
        prediction_time = prediction.get("prediction_time_seconds", 0.0)
        st.metric("Inference Time", f"{prediction_time:.4f} s")


# =============================================================================
# PROBABILITY SECTION
# =============================================================================


def render_probability_section(probabilities: dict[str, float]) -> None:
    """Render animated probability bars for each class."""

    st.markdown("### 📊 Class Probabilities")

    sorted_probabilities = sorted(
        probabilities.items(),
        key=lambda item: item[1],
        reverse=True,
    )

    for class_name, probability in sorted_probabilities:
        st.markdown(
            render_probability_bar(class_name, probability),
            unsafe_allow_html=True,
        )


# =============================================================================
# EMPTY STATE
# =============================================================================


def render_empty_state() -> None:
    """Render the initial empty state before an image is uploaded."""

    st.markdown(
        """
        <div class="card" style="text-align:center;">
            <h3>🍎 Ready for Analysis</h3>
            <p>
                Upload an apple image to begin AI-powered quality detection,
                confidence analysis, and Grad-CAM explainability visualization.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


# =============================================================================
# APPLICATION FOOTER
# =============================================================================


def render_app_footer() -> None:
    """Render the application footer."""

    st.markdown(render_footer(), unsafe_allow_html=True)


# =============================================================================
# GRAD-CAM GENERATION
# =============================================================================


def create_gradcam_overlay(
    model,
    image_or_path: Image.Image | Path | str,
    class_index: int | None = None,
) -> Image.Image:
    """Generate a Grad-CAM overlay image using the GradCAM API."""

    if isinstance(image_or_path, Image.Image):
        original_image = image_or_path.convert("RGB")
    else:
        original_image = Image.open(image_or_path).convert("RGB")

    gradcam = GradCAM(model)
    input_tensor = prepare_image_for_model(original_image, model)

    return gradcam.generate_overlay(
        original_image=original_image,
        preprocessed_image=input_tensor,
        alpha=0.4,
        class_index=class_index,
    )


# =============================================================================
# GRAD-CAM COMPARISON DISPLAY
# =============================================================================


def render_gradcam_comparison(original_image, gradcam_image) -> None:
    """Render a side-by-side Grad-CAM comparison."""

    st.markdown("### 🔍 Grad-CAM Explainability")

    col1, col2 = st.columns(2)

    with col1:
        render_image_preview(original_image, "Original Image")

    with col2:
        render_image_preview(gradcam_image, "Grad-CAM Overlay")

    st.markdown(
        """
        <div class="success-strip">
            <b>Interpretation:</b> Red and yellow regions indicate the
            image areas that contributed most strongly to the model's prediction.
        </div>
        """,
        unsafe_allow_html=True,
    )


# =============================================================================
# REPORT DOWNLOADS
# =============================================================================


def render_report_downloads(report_paths: dict[str, Path]) -> None:
    """Render functional report download buttons."""

    col1, col2, col3 = st.columns(3)

    json_path = report_paths.get("json")
    csv_path = report_paths.get("csv")
    pdf_path = report_paths.get("pdf")

    with col1:
        if json_path and json_path.exists():
            st.download_button(
                label="📄 JSON Report",
                data=json_path.read_bytes(),
                file_name=json_path.name,
                mime="application/json",
                width="stretch",
            )

    with col2:
        if csv_path and csv_path.exists():
            st.download_button(
                label="📊 CSV Report",
                data=csv_path.read_bytes(),
                file_name=csv_path.name,
                mime="text/csv",
                width="stretch",
            )

    with col3:
        if pdf_path and pdf_path.exists():
            st.download_button(
                label="📑 PDF Report",
                data=pdf_path.read_bytes(),
                file_name=pdf_path.name,
                mime="application/pdf",
                width="stretch",
            )


def _image_digest(image: Image.Image, uploaded_file: Any = None) -> str:
    """Compute a stable SHA-256 digest for the uploaded or decoded image."""

    if uploaded_file is not None:
        return hashlib.sha256(uploaded_file.getvalue()).hexdigest()
    return hashlib.sha256(image.tobytes()).hexdigest()


def _normalize_ui_prediction(result: dict[str, Any], model_name: str) -> dict[str, Any]:
    """Normalize prediction result dictionary for UI rendering and reporting."""

    return {
        "predicted_class": result.get("predicted_class", "Unknown"),
        "confidence": float(result.get("confidence", 0.0)),
        "confidence_percentage": result.get("confidence_percentage", "0.00%"),
        "probabilities": result.get("probabilities", {}),
        "model_name": result.get("model_name", model_name),
        "prediction_time_seconds": float(result.get("prediction_time_seconds", 0.0)),
        "is_confident": bool(result.get("is_confident", False)),
    }


def _render_detailed_prediction_outputs(
    image: Image.Image,
    prediction_result: dict[str, Any],
    model_name: str,
    image_name: str,
    use_backend: bool = False,
    uploaded_file: Any = None,
    section_title: str = "🧠 Prediction Results",
) -> None:
    """Render prediction card, probabilities, Grad-CAM, and downloadable reports."""

    st.markdown("---")
    st.header(section_title)

    render_prediction_card(prediction_result)
    render_metrics_dashboard(prediction_result)

    probabilities = prediction_result.get("probabilities", {})
    if probabilities:
        render_probability_section(probabilities)

    digest = _image_digest(image, uploaded_file)
    artifact_key = (
        digest,
        model_name,
        prediction_result.get("predicted_class"),
        bool(use_backend),
    )

    artifact_cache: dict[Any, dict[str, Any]] = st.session_state.setdefault(
        "appleguard_artifact_cache", {}
    )
    cached_artifacts = artifact_cache.get(artifact_key)

    if cached_artifacts is None:
        gradcam_image = None
        gradcam_error: str | None = None

        if ENABLE_GRADCAM:
            try:
                predicted_class = prediction_result.get("predicted_class")
                class_index = (
                    CLASS_NAMES.index(predicted_class)
                    if predicted_class in CLASS_NAMES
                    else None
                )

                if use_backend and uploaded_file is not None:
                    from api.api_Client import generate_gradcam

                    uploaded_file.seek(0)
                    gradcam_image = generate_gradcam(
                        uploaded_file, model_name, class_index
                    )
                else:
                    model = load_model(model_name)
                    gradcam_image = create_gradcam_overlay(
                        model, image, class_index=class_index
                    )
            except Exception as error:
                gradcam_error = str(error)

        with TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)
            original_path = tmp_root / "uploaded_apple.png"
            image.save(original_path, format="PNG")

            gradcam_path: Path | None = None
            if gradcam_image is not None:
                gradcam_path = tmp_root / "gradcam_overlay.png"
                gradcam_image.save(gradcam_path, format="PNG")

            report_paths = generate_complete_report(
                prediction_result=prediction_result,
                image_name=image_name,
                image_path=original_path,
                gradcam_path=gradcam_path,
            )

        _append_to_history(image_name, prediction_result)

        cached_artifacts = {
            "gradcam_image": gradcam_image,
            "gradcam_error": gradcam_error,
            "report_paths": report_paths,
        }
        # Keep the cache bounded to the most recent 6 artifact bundles
        if len(artifact_cache) >= 6:
            oldest_key = next(iter(artifact_cache))
            artifact_cache.pop(oldest_key, None)
        artifact_cache[artifact_key] = cached_artifacts

    gradcam_image = cached_artifacts["gradcam_image"]
    gradcam_error = cached_artifacts["gradcam_error"]
    report_paths = cached_artifacts["report_paths"]

    if ENABLE_GRADCAM:
        if gradcam_image is not None:
            render_gradcam_comparison(image, gradcam_image)
        elif gradcam_error:
            st.warning(f"Grad-CAM unavailable: {gradcam_error}")

    st.markdown("---")
    st.header("📄 Download Reports")
    render_report_downloads(report_paths)
    st.success("✅ Analysis and report generation completed successfully.")


def render_prediction_workflow(
    uploaded_file,
    model_name: str,
    use_backend: bool = True,
) -> None:
    """Run the complete AppleGuard prediction workflow."""

    uploaded_file.seek(0)
    image = Image.open(uploaded_file).convert("RGB")
    render_image_preview(image)

    digest = _image_digest(image, uploaded_file)
    pred_cache: dict[Any, dict[str, Any]] = st.session_state.setdefault(
        "appleguard_single_pred_cache", {}
    )
    cache_key = (digest, model_name, bool(use_backend))

    with st.spinner("🧠 Analyzing apple quality..."):
        try:
            prediction_result = pred_cache.get(cache_key)
            if prediction_result is None:
                uploaded_file.seek(0)

                if use_backend:
                    from api.api_Client import predict_image as backend_predict_image

                    result = backend_predict_image(uploaded_file, model_name)
                else:
                    from src.predict import predict_image as local_predict_image

                    result = local_predict_image(image, model_name)

                prediction_result = _normalize_ui_prediction(result, model_name)
                if len(pred_cache) >= 12:
                    oldest_key = next(iter(pred_cache))
                    pred_cache.pop(oldest_key, None)
                pred_cache[cache_key] = prediction_result

            _render_detailed_prediction_outputs(
                image=image,
                prediction_result=prediction_result,
                model_name=model_name,
                image_name=uploaded_file.name,
                use_backend=use_backend,
                uploaded_file=uploaded_file,
            )
        except Exception as error:
            st.error(f"Prediction or report generation failed: {error}")


# =============================================================================
# MESSAGE HELPERS
# =============================================================================


def render_error_message(message: str) -> None:
    """Render a styled error message."""

    st.error(f"❌ {message}")


# =============================================================================
# MODEL COMPARISON WORKFLOW
# =============================================================================


def _select_model_from_comparison(model_name: str) -> None:
    """Sync both sidebar and comparison model selectors to ``model_name``."""

    st.session_state.appleguard_model = model_name
    st.session_state.comparison_model_choice = model_name


def _on_comparison_choice_change() -> None:
    """Propagate comparison selectbox choice into active session model."""

    chosen = st.session_state.get("comparison_model_choice")
    if chosen:
        st.session_state.appleguard_model = chosen


def _get_comparison_results(
    image: Image.Image,
    model_names: list[str],
    uploaded_file: Any = None,
    use_backend: bool = False,
) -> dict[str, dict[str, Any]]:
    """Run or retrieve cached multi-model predictions for the current image."""

    image_digest = _image_digest(image, uploaded_file)
    cache_key = (image_digest, tuple(model_names), bool(use_backend))
    cached = st.session_state.get("appleguard_comparison_cache")
    if isinstance(cached, dict) and cached.get("key") == cache_key:
        return cached["results"]

    results: dict[str, dict[str, Any]] = {}

    if use_backend and uploaded_file is not None:
        try:
            from api.api_Client import predict_best_model as backend_predict_best

            uploaded_file.seek(0)
            combined = backend_predict_best(uploaded_file)
            for item in combined.get("all_predictions") or []:
                name = item.get("model_name") or item.get("model")
                if name:
                    if "error" in item:
                        results[name] = item
                    else:
                        results[name] = _normalize_ui_prediction(item, name)
        except Exception:
            results = {}

    missing = [name for name in model_names if name not in results]
    if missing:
        local_results = compare_models(image, missing)
        for name in missing:
            if name in local_results:
                results[name] = local_results[name]

    ordered_results = {
        name: results[name] for name in model_names if name in results
    }
    st.session_state["appleguard_comparison_cache"] = {
        "key": cache_key,
        "results": ordered_results,
    }
    return ordered_results


def render_model_benchmarks_table(model_names: list[str] | None = None) -> None:
    """Render a summary table of all registered models and their recorded metrics."""

    names = model_names or list(MODELS.keys())
    rows = []
    for name in names:
        info = MODELS.get(name, {})
        meta = MODEL_METADATA.get(name, {})
        rows.append(
            {
                "Model": name,
                "Architecture": info.get("architecture", "-"),
                "Checkpoint": info.get("filename", "-"),
                "Val Accuracy": meta.get("validation_accuracy"),
                "Test Accuracy": meta.get("test_accuracy"),
                "Test Precision": meta.get("test_precision"),
                "Test Recall": meta.get("test_recall"),
                "Test F1": meta.get("test_f1_score"),
                "Recommended": bool(meta.get("recommended", False)),
            }
        )

    df = pd.DataFrame(rows)
    st.dataframe(
        df,
        column_config={
            "Val Accuracy": st.column_config.NumberColumn(
                "Val Accuracy", format="percent"
            ),
            "Test Accuracy": st.column_config.NumberColumn(
                "Test Accuracy", format="percent"
            ),
            "Test Precision": st.column_config.NumberColumn(
                "Test Precision", format="percent"
            ),
            "Test Recall": st.column_config.NumberColumn(
                "Test Recall", format="percent"
            ),
            "Test F1": st.column_config.NumberColumn("Test F1", format="percent"),
            "Recommended": st.column_config.CheckboxColumn("Recommended"),
        },
        hide_index=True,
    )


def render_model_comparison(
    image: Image.Image,
    model_names: list[str] | None = None,
    uploaded_file: Any = None,
    use_backend: bool = False,
) -> None:
    """Run the uploaded image through every registered model, compare, and predict."""

    target_models = model_names or list(MODELS.keys())
    image_name = getattr(uploaded_file, "name", "uploaded_image.png")

    st.markdown("### 🧪 All-Model Predictions & Comparison")

    with st.spinner(
        f"Running predictions across {len(target_models)} registered models..."
    ):
        results = _get_comparison_results(
            image=image,
            model_names=target_models,
            uploaded_file=uploaded_file,
            use_backend=use_backend,
        )

    rows = []
    chart_rows = []
    for model_name, result in results.items():
        info = MODELS.get(model_name, {})
        meta = MODEL_METADATA.get(model_name, {})
        test_acc = meta.get("test_accuracy")

        if "error" in result:
            rows.append(
                {
                    "Model": model_name,
                    "Architecture": info.get("architecture", "-"),
                    "Prediction": "Error",
                    "Confidence": None,
                    "Fresh": None,
                    "Formalin-mixed": None,
                    "Test Accuracy": test_acc,
                    "Time (s)": None,
                    "Status": f"Error: {result['error']}",
                }
            )
        else:
            probs = result.get("probabilities", {})
            fresh_prob = float(probs.get("Fresh", 0.0))
            formalin_prob = float(probs.get("Formalin-mixed", 0.0))
            conf = float(result.get("confidence", 0.0))
            rows.append(
                {
                    "Model": model_name,
                    "Architecture": info.get("architecture", "-"),
                    "Prediction": result.get("predicted_class", "Unknown"),
                    "Confidence": conf,
                    "Fresh": fresh_prob,
                    "Formalin-mixed": formalin_prob,
                    "Test Accuracy": test_acc,
                    "Time (s)": float(result.get("prediction_time_seconds", 0.0)),
                    "Status": "OK",
                }
            )
            chart_rows.append(
                {
                    "Model": model_name,
                    "Fresh": round(fresh_prob * 100, 2),
                    "Formalin-mixed": round(formalin_prob * 100, 2),
                }
            )

    comparison_df = pd.DataFrame(rows)
    st.dataframe(
        comparison_df,
        column_config={
            "Confidence": st.column_config.ProgressColumn(
                "Confidence",
                min_value=0.0,
                max_value=1.0,
                format="percent",
            ),
            "Fresh": st.column_config.NumberColumn("Fresh", format="percent"),
            "Formalin-mixed": st.column_config.NumberColumn(
                "Formalin-mixed", format="percent"
            ),
            "Test Accuracy": st.column_config.NumberColumn(
                "Test Accuracy", format="percent"
            ),
            "Time (s)": st.column_config.NumberColumn("Time (s)", format="%.4f s"),
        },
        hide_index=True,
    )

    if chart_rows:
        st.markdown("#### 📊 Class Probability Comparison (%)")
        chart_df = pd.DataFrame(chart_rows).set_index("Model")
        st.bar_chart(chart_df)

    successful = {k: v for k, v in results.items() if "error" not in v}
    if not successful:
        st.error("All models failed to produce a prediction for this image.")
        return

    best_confidence_model = max(
        successful,
        key=lambda name: successful[name].get("confidence", 0.0),
    )
    benchmarked = [
        name
        for name in successful
        if isinstance(MODEL_METADATA.get(name, {}).get("test_accuracy"), (int, float))
    ]
    best_benchmark_model = (
        max(
            benchmarked,
            key=lambda name: float(MODEL_METADATA[name]["test_accuracy"]),
        )
        if benchmarked
        else best_confidence_model
    )

    st.markdown("### 🏆 Choose the Best Model for Final Prediction")
    st.caption(
        "Review all model outputs above, then pick the model you want to use "
        "for the final prediction card, Grad-CAM explainability, and downloadable reports."
    )

    col_best_conf, col_best_acc = st.columns(2)
    with col_best_conf, st.container(border=True):
        best_conf_res = successful[best_confidence_model]
        st.metric(
            "Highest Confidence (This Image)",
            best_confidence_model,
            delta=f"{best_conf_res['predicted_class']} · {best_conf_res['confidence_percentage']}",
        )
        st.button(
            "Use highest-confidence model",
            key="use_best_confidence_model_btn",
            on_click=_select_model_from_comparison,
            args=(best_confidence_model,),
            width="stretch",
        )

    with col_best_acc, st.container(border=True):
        bench_acc = MODEL_METADATA.get(best_benchmark_model, {}).get("test_accuracy")
        bench_delta = (
            f"Verified test accuracy: {bench_acc * 100:.2f}%"
            if isinstance(bench_acc, (int, float))
            else "Based on current image confidence"
        )
        st.metric(
            "Highest Verified Test Accuracy",
            best_benchmark_model,
            delta=bench_delta,
        )
        st.button(
            "Use highest-accuracy model",
            key="use_best_accuracy_model_btn",
            on_click=_select_model_from_comparison,
            args=(best_benchmark_model,),
            width="stretch",
        )

    choices = list(successful)
    current_model = st.session_state.get("appleguard_model")
    if current_model not in choices:
        current_model = best_benchmark_model
        st.session_state.appleguard_model = current_model

    st.session_state.comparison_model_choice = current_model

    chosen_model = st.selectbox(
        "Active model for final prediction, Grad-CAM & reports",
        choices,
        key="comparison_model_choice",
        on_change=_on_comparison_choice_change,
    )

    chosen_result = _normalize_ui_prediction(successful[chosen_model], chosen_model)
    _render_detailed_prediction_outputs(
        image=image,
        prediction_result=chosen_result,
        model_name=chosen_model,
        image_name=image_name,
        use_backend=use_backend,
        uploaded_file=uploaded_file,
        section_title=f"🧠 Final Prediction ({chosen_model})",
    )


# =============================================================================
# PUBLIC EXPORTS
# =============================================================================

__all__ = [
    "create_gradcam_overlay",
    "render_app_footer",
    "render_app_header",
    "render_empty_state",
    "render_error_message",
    "render_gradcam_comparison",
    "render_history_sidebar",
    "render_image_preview",
    "render_metrics_dashboard",
    "render_model_benchmarks_table",
    "render_model_comparison",
    "render_prediction_card",
    "render_prediction_workflow",
    "render_probability_section",
    "render_report_downloads",
    "render_sidebar_panel",
    "render_upload_section",
]
