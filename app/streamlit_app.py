"""
===============================================================================
AppleGuard AI — Streamlit Application Entry Point
===============================================================================

Project      : AppleGuard AI
Author       : Group 16
Institution  : University of Uyo
Department   : Computer Engineering
Year         : 2026

Run with:
    streamlit run app/streamlit_app.py
===============================================================================
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st
from PIL import Image

# =============================================================================
# PROJECT ROOT ON PATH
# =============================================================================

ROOT_DIR = Path(__file__).resolve().parent.parent

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.components import (  # noqa: E402
    render_app_footer,
    render_app_header,
    render_empty_state,
    render_history_sidebar,
    render_image_preview,
    render_model_benchmarks_table,
    render_model_comparison,
    render_prediction_workflow,
    render_sidebar_panel,
    render_upload_section,
)
from app.theme import initialize_theme, render_theme_preview, theme_selector  # noqa: E402
from src.config import (  # noqa: E402
    APP_TITLE,
    DEFAULT_MODEL,
    ENABLE_MODEL_COMPARISON,
    ENABLE_PREDICTION_HISTORY,
    ENABLE_THEME_SWITCHING,
    FAVICON_PATH,
    LAYOUT,
    LOGO_DARK_PATH,
    LOGO_PATH,
    MODELS,
    PROJECT_VERSION,
    SHOW_MODEL_AUTHOR,
    SHOW_MODEL_INFORMATION,
    SHOW_MODEL_PERFORMANCE,
    SIDEBAR_STATE,
    get_model_metadata,
)
from src.predict import get_available_model_names  # noqa: E402

VERSION = PROJECT_VERSION

# =============================================================================
# PAGE CONFIGURATION
# =============================================================================

_page_icon = "🍎" if not FAVICON_PATH.exists() else str(FAVICON_PATH)

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=_page_icon,
    layout=LAYOUT,
    initial_sidebar_state=SIDEBAR_STATE,
)

# =============================================================================
# THEME INITIALIZATION
# =============================================================================

active_theme = initialize_theme(render_controls=False)

# =============================================================================
# SESSION STATE & HELPERS
# =============================================================================

st.session_state.setdefault("appleguard_model", DEFAULT_MODEL)


@st.cache_data(ttl=15, show_spinner=False)
def _discover_models() -> tuple[bool, list[str]]:
    """Discover available models via FastAPI first, with local disk fallback."""

    try:
        from api.api_Client import check_backend
        from api.api_Client import get_available_models as fetch_backend_models

        if check_backend():
            model_data = fetch_backend_models()
            backend_models = [
                model["name"]
                for model in model_data
                if model.get("available", False)
            ]
            if backend_models:
                return True, backend_models
    except Exception:
        pass

    return False, get_available_model_names()


def _on_sidebar_model_change() -> None:
    """Propagate sidebar model selection into shared session state."""

    chosen = st.session_state.get("sidebar_model_select")
    if chosen:
        st.session_state.appleguard_model = chosen


def _pick_metric(
    metadata: dict,
    test_key: str,
    val_key: str,
) -> tuple[float | None, str]:
    """Return the preferred numeric metric value and whether it is Test or Val."""

    test_val = metadata.get(test_key)
    if isinstance(test_val, (int, float)):
        return float(test_val), "Test"

    val_val = metadata.get(val_key)
    if isinstance(val_val, (int, float)):
        return float(val_val), "Validation"

    return None, "Recorded"


# =============================================================================
# SIDEBAR BRANDING, NAVIGATION, MODEL ENGINE & THEME
# =============================================================================

with st.sidebar:
    is_dark = active_theme.get("mode") == "dark"
    logo_path = (
        LOGO_DARK_PATH
        if is_dark and LOGO_DARK_PATH.exists()
        else LOGO_PATH
    )

    if logo_path.exists():
        st.image(str(logo_path), width=220)
    else:
        st.markdown("## 🍎 AppleGuard AI")

    st.caption("AI Quality Screening Platform")
    st.markdown("---")

    page = st.radio(
        "Navigation",
        [
            "🏠 Home",
            "🔍 Apple Quality Detection",
            "📚 Safety & Quality Guide",
            "📈 Model Performance",
            "ℹ️ About",
        ],
        label_visibility="collapsed",
    )

    st.markdown("---")

    st.subheader("🧠 Model Engine")

    backend_available, available_models = _discover_models()

    if not backend_available:
        st.info("Using local prediction engine (FastAPI offline).")

    if not available_models:
        st.error("No AI models were found in the models directory.")
        st.stop()

    current_model = st.session_state.get("appleguard_model", DEFAULT_MODEL)
    if current_model not in available_models:
        current_model = (
            DEFAULT_MODEL
            if DEFAULT_MODEL in available_models
            else available_models[0]
        )
        st.session_state.appleguard_model = current_model

    st.session_state.sidebar_model_select = current_model

    DISPLAY_NAMES = {
        name: name for name in MODELS
    }

    selected_model = st.selectbox(
        f"Active model ({len(available_models)} loaded)",
        available_models,
        key="sidebar_model_select",
        on_change=_on_sidebar_model_change,
        format_func=lambda x: DISPLAY_NAMES.get(x, str(x)),
    )

    st.session_state.appleguard_model = selected_model

    if SHOW_MODEL_INFORMATION or SHOW_MODEL_PERFORMANCE:
        model_info = MODELS.get(selected_model, {})
        metadata = get_model_metadata(selected_model)

        with st.expander("📊 Model Details", expanded=False):
            if SHOW_MODEL_INFORMATION and model_info:
                st.caption(f"**Architecture:** {model_info.get('architecture', '-')}")
                if SHOW_MODEL_AUTHOR and model_info.get("author"):
                    st.caption(f"**Author:** {model_info['author']}")

            if metadata:
                accuracy, acc_split = _pick_metric(
                    metadata, "test_accuracy", "validation_accuracy"
                )
                precision, _ = _pick_metric(
                    metadata, "test_precision", "validation_precision"
                )
                recall, _ = _pick_metric(
                    metadata, "test_recall", "validation_recall"
                )

                if SHOW_MODEL_PERFORMANCE:
                    if accuracy is not None:
                        st.metric(f"{acc_split} Accuracy", f"{accuracy * 100:.2f}%")
                    if precision is not None:
                        st.metric("Precision", f"{precision * 100:.2f}%")
                    if recall is not None:
                        st.metric("Recall", f"{recall * 100:.2f}%")

                if metadata.get("recommended"):
                    st.success("✅ Recommended model")
            elif not model_info:
                st.caption("No performance metrics recorded for this model yet.")

    compare_mode = False
    if ENABLE_MODEL_COMPARISON and len(available_models) > 1:
        compare_mode = st.checkbox(
            "Compare all registered models",
            value=False,
            help="Runs the uploaded image through every available registered model.",
        )

    if ENABLE_THEME_SWITCHING:
        st.markdown("---")
        st.subheader("🎨 Appearance")
        chosen_theme = theme_selector()
        render_theme_preview(chosen_theme)

    render_sidebar_panel()

    if ENABLE_PREDICTION_HISTORY:
        render_history_sidebar()

# =============================================================================
# PAGE ROUTING
# =============================================================================

if page == "🏠 Home":
    render_app_header()

    st.markdown("## 🍎 AI-Powered Apple Safety Screening")

    st.markdown(
        """
        AppleGuard AI uses **deep learning**, **computer vision**, and
        **explainable AI (Grad-CAM)** to analyze apple surface characteristics
        and classify apples as **Fresh** or **Potentially Formalin-Mixed**.

        The system is designed for **food safety screening, research,
        education, and demonstration purposes**.
        """
    )

    st.markdown("### 🚀 Platform Highlights")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Quality Classes", "2")

    with col2:
        st.metric("Available Models", str(len(available_models)))

    with col3:
        st.metric("Version", f"v{VERSION}")

    st.markdown("---")

    st.markdown("### 🔬 Core Capabilities")

    feature_col1, feature_col2 = st.columns(2)

    with feature_col1:
        st.markdown(
            """
            - 🍏 **Fresh Apple Detection**
            - 🚨 **Potential Formalin Screening**
            - 📊 **Confidence Score Analysis**
            - 🔍 **Grad-CAM Explainability**
            """
        )

    with feature_col2:
        st.markdown(
            """
            - 📑 **Professional PDF Reports**
            - 📈 **Model Performance Tracking**
            - 🧠 **Multi-Model Comparison**
            - 🕒 **Prediction History Management**
            """
        )

elif page == "🔍 Apple Quality Detection":
    st.markdown(
        """
        <div style="margin-bottom:1.5rem;">
            <h1 style="font-size:2.25rem;font-weight:700;margin-bottom:0.25rem;">
                Apple Quality Detection Studio
            </h1>
            <p style="opacity:0.8;font-size:1rem;">
                Upload an apple image for AI-powered freshness and formalin screening.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    uploaded_file = render_upload_section()

    if uploaded_file is not None:
        if compare_mode:
            uploaded_file.seek(0)
            image = Image.open(uploaded_file).convert("RGB")
            render_image_preview(image)
            render_model_comparison(
                image,
                available_models,
                uploaded_file=uploaded_file,
                use_backend=backend_available,
            )
        else:
            render_prediction_workflow(
                uploaded_file,
                model_name=selected_model,
                use_backend=backend_available,
            )
    else:
        render_empty_state()

elif page == "📚 Safety & Quality Guide":
    st.markdown("# 📚 Apple Safety & Quality Guide")

    st.info(
        "Use this section to provide guidance about identifying fresh apples, "
        "safe storage practices, washing procedures, and food safety recommendations."
    )

    st.markdown("### 🍏 Fresh Apple Indicators")

    st.markdown(
        """
        - Firm and evenly textured skin
        - Natural color distribution
        - Fresh fruity aroma
        - No unusual chemical smell
        - No excessive glossy coating
        """
    )

    st.markdown("### 🚨 Possible Warning Signs")

    st.markdown(
        """
        - Unnatural excessive shine
        - Strong chemical or preservative odor
        - Unusually rigid surface texture
        - Discoloration inconsistent with the apple variety
        - Sticky or residue-like surface appearance
        """
    )

elif page == "📈 Model Performance":
    st.markdown("# 📈 Model Performance Dashboard")

    active_metadata = get_model_metadata(selected_model)

    metric_col1, metric_col2, metric_col3 = st.columns(3)

    with metric_col1:
        accuracy, acc_split = _pick_metric(
            active_metadata, "test_accuracy", "validation_accuracy"
        )
        st.metric(
            f"{acc_split} Accuracy",
            f"{accuracy * 100:.2f}%" if accuracy is not None else "N/A",
        )

    with metric_col2:
        precision, _ = _pick_metric(
            active_metadata, "test_precision", "validation_precision"
        )
        st.metric(
            "Precision",
            f"{precision * 100:.2f}%" if precision is not None else "N/A",
        )

    with metric_col3:
        recall, _ = _pick_metric(
            active_metadata, "test_recall", "validation_recall"
        )
        st.metric(
            "Recall",
            f"{recall * 100:.2f}%" if recall is not None else "N/A",
        )

    st.markdown("---")
    st.markdown(f"### 🧠 Active Model: `{selected_model}`")
    st.json(active_metadata or {"message": "No metadata available."})

    st.markdown("---")
    st.markdown("### 📋 All Registered Models Benchmark")
    render_model_benchmarks_table(available_models)

elif page == "ℹ️ About":
    st.markdown("# ℹ️ About AppleGuard AI")

    st.markdown(
        f"""
        **AppleGuard AI** is a computer vision research platform developed for
        automated apple quality assessment using **deep learning** and
        **explainable AI techniques**.

        ### Project Information

        - **Institution:** University of Uyo
        - **Department:** Computer Engineering
        - **Team:** Group 16
        - **Version:** v{VERSION}
        - **Framework:** TensorFlow / Keras
        - **Interface:** Streamlit Enterprise UI

        ### Research Objectives

        - Develop an AI-based apple quality screening system.
        - Detect potentially formalin-treated apples from images.
        - Provide interpretable predictions using Grad-CAM.
        - Generate professional downloadable analysis reports.
        """
    )

# =============================================================================
# FOOTER
# =============================================================================

render_app_footer()
