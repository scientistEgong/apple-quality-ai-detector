"""
AppleGuard AI — Grad-CAM Test Script
Tests the complete Grad-CAM pipeline using the exported API from gradcam.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import tensorflow as tf
from PIL import Image

from src.config import (
    CLASS_NAMES,
    get_default_model_path,
)
from src.gradcam import (
    GradCAM,
    array_to_image,
    find_last_conv_layer,
    generate_heatmap,
    overlay_heatmap,
    save_gradcam,
    validate_gradcam_enabled,
)
from src.preprocess import prepare_image_for_model


def main() -> None:
    """Run an end-to-end Grad-CAM verification against the default model."""

    test_image = Path("test_images/apple.png")
    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)

    print("=" * 60)
    print("APPLEGUARD AI — GRAD-CAM TEST")
    print("=" * 60)

    validate_gradcam_enabled()
    print("[INFO] Grad-CAM is enabled")

    if not test_image.exists():
        raise FileNotFoundError(
            f"Test image not found: {test_image}\n"
            "Create a folder named 'test_images' and place an apple image inside it."
        )

    model_path = get_default_model_path()
    print(f"[INFO] Loading model: {model_path}")
    model = tf.keras.models.load_model(model_path, compile=False)
    print("[INFO] Model loaded successfully")

    last_conv_layer = find_last_conv_layer(model)
    print(f"[INFO] Last convolutional layer: {last_conv_layer}")

    print(f"[INFO] Loading image: {test_image}")
    original_image = Image.open(test_image).convert("RGB")

    input_tensor = prepare_image_for_model(original_image, model)
    print(f"[INFO] Input tensor shape: {input_tensor.shape}")

    predictions = np.asarray(model(input_tensor, training=False))
    if predictions.shape[-1] == 1:
        prob = float(predictions[0][0])
        predicted_index = 1 if prob >= 0.5 else 0
    else:
        predicted_index = int(np.argmax(predictions[0]))

    print(
        f"[INFO] Predicted class: {CLASS_NAMES[predicted_index]} "
        f"(index={predicted_index})"
    )

    heatmap = generate_heatmap(
        model=model,
        image=input_tensor,
        last_conv_layer_name=last_conv_layer,
        class_index=predicted_index,
    )
    print(f"[INFO] Heatmap generated: {heatmap.shape}")

    overlay_image = overlay_heatmap(
        original_image=original_image,
        heatmap=heatmap,
        alpha=0.4,
    )
    print("[INFO] Overlay created successfully")
    print(f"[INFO] Overlay size: {overlay_image.size}")

    overlay_path = output_dir / "gradcam_overlay.png"
    heatmap_path = output_dir / "gradcam_heatmap.png"

    overlay_image.save(overlay_path)
    save_gradcam(array_to_image(heatmap), heatmap_path)

    print("[INFO] Testing GradCAM class API...")
    gradcam = GradCAM(model)
    class_overlay = gradcam.generate_overlay(
        original_image=original_image,
        preprocessed_image=input_tensor,
        alpha=0.4,
        class_index=predicted_index,
    )

    class_overlay_path = output_dir / "gradcam_class_overlay.png"
    class_overlay.save(class_overlay_path)
    print("[INFO] GradCAM class API test successful")

    print()
    print("=" * 60)
    print("GRAD-CAM TEST COMPLETED SUCCESSFULLY")
    print("=" * 60)
    print(f"Overlay image : {overlay_path}")
    print(f"Heatmap image : {heatmap_path}")
    print(f"Class overlay : {class_overlay_path}")
    print("=" * 60)


if __name__ == "__main__":
    main()
