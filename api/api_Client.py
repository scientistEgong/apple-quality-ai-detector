
"""
===============================================================================
AppleGuard AI — Streamlit API Client
===============================================================================
Handles communication between the Streamlit frontend and the FastAPI backend.
===============================================================================
"""

from __future__ import annotations

from io import BytesIO

import requests
from PIL import Image
import os

from src.config import API_TIMEOUT_SECONDS, DEFAULT_API_BASE_URL

API_BASE_URL = os.getenv("APPLEGUARD_API_URL", DEFAULT_API_BASE_URL).rstrip("/") + "/api/v1"


def _upload(uploaded_file) -> dict:
    uploaded_file.seek(0)
    return {
        "file": (
            getattr(uploaded_file, "name", "apple-image.jpg"),
            uploaded_file.getvalue(),
            getattr(uploaded_file, "type", None) or "image/jpeg",
        )
    }


def _normalize_prediction(result: dict) -> dict:
    """Normalize FastAPI's public response to the UI prediction shape."""
    confidence = float(result.get("confidence", 0.0))
    percent = result.get("confidence_percentage")
    if percent is None:
        percent = f"{float(result.get('confidence_percent', confidence * 100)):.2f}%"
    elif isinstance(percent, (int, float)):
        percent = f"{percent:.2f}%"
    return {
        "predicted_class": result.get("predicted_class", result.get("prediction", "Unknown")),
        "confidence": confidence,
        "confidence_percentage": percent,
        "probabilities": result.get("probabilities", {}),
        "model_name": result.get("model_name", result.get("model", "Unknown")),
        "prediction_time_seconds": result.get("prediction_time_seconds", 0.0),
        "is_confident": result.get("is_confident", False),
    }


def check_backend() -> bool:
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=3)
        response.raise_for_status()
        return True
    except requests.RequestException:
        return False


def predict_image(uploaded_file, model_name: str) -> dict:
    """Send an uploaded image to the FastAPI prediction endpoint."""

    response = requests.post(
        f"{API_BASE_URL}/predict",
        params={"model_name": model_name},
        files=_upload(uploaded_file),
        timeout=API_TIMEOUT_SECONDS,
    )

    response.raise_for_status()

    return _normalize_prediction(response.json())


def predict_best_model(uploaded_file) -> dict:
    """Send an image to the combined prediction endpoint."""

    response = requests.post(
        f"{API_BASE_URL}/predict/combined",
        files=_upload(uploaded_file),
        timeout=API_TIMEOUT_SECONDS,
    )

    response.raise_for_status()

    return _normalize_prediction(response.json())


def generate_gradcam(uploaded_file, model_name: str, class_index: int | None = None) -> Image.Image:
    """Request a Grad-CAM overlay from the FastAPI backend."""

    params = {"model_name": model_name}
    if class_index is not None:
        params["class_index"] = class_index
    response = requests.post(
        f"{API_BASE_URL}/gradcam",
        params=params,
        files=_upload(uploaded_file),
        timeout=API_TIMEOUT_SECONDS,
    )

    response.raise_for_status()

    return Image.open(BytesIO(response.content)).convert("RGB")


def get_available_models() -> list[dict]:
    """Fetch available models from the backend."""

    response = requests.get(
        f"{API_BASE_URL}/models",
        timeout=5,
    )

    response.raise_for_status()

    return response.json()

