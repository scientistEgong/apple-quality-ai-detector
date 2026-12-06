
"""
===============================================================================
AppleGuard AI — Grad-CAM Visualization Module
===============================================================================

Project      : AppleGuard AI
Author       : Group 16
Institution  : University of Uyo
Department   : Computer Engineering
Year         : 2026

Description
-----------
Provides Grad-CAM (Gradient-weighted Class Activation Mapping)
visualizations for CNN-based explainability.

Responsibilities
----------------
- Locate the last convolutional layer
- Generate Grad-CAM heatmaps
- Overlay heatmaps on original images
- Save Grad-CAM visualizations
- Convert between NumPy arrays and PIL Images

This module MUST NOT:
- Perform predictions
- Load models automatically
- Generate reports
- Render Streamlit UI
- Create FastAPI routes
===============================================================================
"""

from __future__ import annotations

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================
import logging
from pathlib import Path

# =============================================================================
# THIRD-PARTY IMPORTS
# =============================================================================
import matplotlib
import numpy as np
import tensorflow as tf
from PIL import Image
from tensorflow.keras.models import Model

# =============================================================================
# LOCAL IMPORTS
# =============================================================================
from src.config import (
    ENABLE_GRADCAM,
    LAST_CONV_LAYER_NAME,
)
from src.helpers import ensure_directory

# =============================================================================
# LOGGER
# =============================================================================

logger = logging.getLogger(__name__)


# =============================================================================
# VALIDATION
# =============================================================================

def validate_gradcam_enabled() -> None:
    """Ensure Grad-CAM is enabled in configuration."""

    if not ENABLE_GRADCAM:
        raise RuntimeError(
            "Grad-CAM is disabled in the configuration."
        )


# =============================================================================
# LAYER DISCOVERY
# =============================================================================


def find_last_conv_layer(model: Model) -> str:
    """Automatically locate the last convolutional layer, including nested models."""

    for layer in reversed(model.layers):

        # Direct Conv2D layer
        if isinstance(layer, tf.keras.layers.Conv2D):
            logger.info(
                "Grad-CAM using layer: %s",
                layer.name,
            )
            return layer.name

        # Nested model (MobileNetV3, EfficientNet, etc.)
        if isinstance(layer, tf.keras.Model):
            for nested_layer in reversed(layer.layers):
                if isinstance(nested_layer, tf.keras.layers.Conv2D):
                    output_shape = getattr(layer, "output_shape", None)
                    if output_shape is None and hasattr(layer, "output"):
                        output_shape = getattr(layer.output, "shape", None)
                    if output_shape is not None and len(output_shape) == 4:
                        # The nested model output stays connected to the outer
                        # graph and yields the final spatial feature map.
                        logger.info(
                            "Grad-CAM using nested model layer: %s",
                            layer.name,
                        )
                        return layer.name
                    logger.info(
                        "Nested convolution layer found in model: %s",
                        layer.name,
                    )
                    break

    raise ValueError(
        "No Conv2D layer found in the supplied model or nested submodels."
    )



# =============================================================================
# HEATMAP GENERATION
# =============================================================================

def _forward_last_layer_logits(
    layer: tf.keras.layers.Layer,
    inputs: tf.Tensor,
) -> tuple[tf.Tensor, tf.Tensor]:
    """Return ``(logits, probabilities)`` for the final classification layer."""

    if isinstance(layer, tf.keras.layers.Dense):
        activation_name = getattr(layer.activation, "__name__", "")
        if activation_name in ("sigmoid", "softmax"):
            logits = tf.linalg.matmul(inputs, layer.kernel)
            if layer.use_bias and layer.bias is not None:
                logits = tf.nn.bias_add(logits, layer.bias)
            probs = (
                tf.sigmoid(logits)
                if activation_name == "sigmoid"
                else tf.nn.softmax(logits, axis=-1)
            )
            return logits, probs

    try:
        outputs = layer(inputs, training=False)
    except TypeError:
        outputs = layer(inputs)

    if outputs.shape[-1] == 1:
        prob = tf.clip_by_value(outputs, 1e-7, 1.0 - 1e-7)
        logits = tf.math.log(prob / (1.0 - prob))
        return logits, outputs

    return outputs, outputs


def generate_heatmap(
    model: Model,
    image: np.ndarray,
    last_conv_layer_name: str | None = None,
    class_index: int | None = None,
) -> np.ndarray:
    """Generate a normalized Grad-CAM heatmap."""

    validate_gradcam_enabled()

    layer_name = (
        last_conv_layer_name
        or LAST_CONV_LAYER_NAME
        or find_last_conv_layer(model)
    )

    image_tensor = tf.convert_to_tensor(image, dtype=tf.float32)
    if image_tensor.ndim == 3:
        image_tensor = tf.expand_dims(image_tensor, axis=0)

    execution_layers = [
        layer
        for layer in model.layers
        if not isinstance(layer, tf.keras.layers.InputLayer)
    ]

    with tf.GradientTape() as tape:
        x = image_tensor
        conv_outputs = None

        # Forward layer-by-layer with training=False so Keras 3 nested models
        # (such as MobileNetV3Small) and data_augmentation layers do not fail
        # with disconnected multi-output Functional graph errors.
        for idx, layer in enumerate(execution_layers):
            is_last_layer = idx == len(execution_layers) - 1
            is_penultimate_before_activation = (
                idx == len(execution_layers) - 2
                and isinstance(execution_layers[-1], tf.keras.layers.Activation)
                and getattr(execution_layers[-1].activation, "__name__", "")
                in ("sigmoid", "softmax")
            )

            if is_last_layer or is_penultimate_before_activation:
                logits, predictions = _forward_last_layer_logits(layer, x)
                x = logits
                if layer.name == layer_name:
                    conv_outputs = x
                    tape.watch(conv_outputs)
                if is_penultimate_before_activation:
                    # Skip the trailing sigmoid/softmax Activation layer so
                    # gradients flow through pre-activation logits cleanly.
                    break
            else:
                try:
                    x = layer(x, training=False)
                except TypeError:
                    x = layer(x)

                if layer.name == layer_name:
                    conv_outputs = x
                    tape.watch(conv_outputs)

        if conv_outputs is None:
            raise ValueError(
                f"Layer '{layer_name}' was not executed during model forward pass."
            )

        # -------------------------------------------------------------
        # Handle binary sigmoid models and multi-class softmax models
        # using unsaturated pre-activation logits.
        # -------------------------------------------------------------
        num_outputs = int(logits.shape[-1])
        if num_outputs == 1:
            if class_index is None:
                target_class = 1 if float(predictions[0, 0]) >= 0.5 else 0
            else:
                if class_index not in (0, 1):
                    raise ValueError(
                        f"Invalid binary class_index {class_index}; expected 0 or 1."
                    )
                target_class = class_index
            class_channel = logits[:, 0] if target_class == 1 else -logits[:, 0]
        else:
            if class_index is None:
                target_class = int(tf.argmax(predictions[0]))
            else:
                if not 0 <= class_index < num_outputs:
                    raise ValueError(
                        f"Invalid class_index {class_index} for {num_outputs} classes."
                    )
                target_class = class_index

            class_channel = logits[:, target_class]

    gradients = tape.gradient(class_channel, conv_outputs)

    if gradients is None:
        raise RuntimeError(
            "Unable to compute Grad-CAM gradients."
        )

    pooled_gradients = tf.reduce_mean(
        gradients,
        axis=(0, 1, 2),
    )

    conv_outputs = conv_outputs[0]

    # Weight feature maps by pooled gradients
    heatmap = tf.reduce_sum(
        conv_outputs * pooled_gradients,
        axis=-1,
    )

    # Apply ReLU
    heatmap = tf.maximum(heatmap, 0)

    max_value = tf.reduce_max(heatmap)

    # Prevent division by zero
    if float(max_value) == 0.0:
        heatmap_shape = tuple(tf.shape(heatmap).numpy())
        return np.zeros(shape=heatmap_shape, dtype=np.float32)

    heatmap = heatmap / max_value

    return heatmap.numpy().astype(np.float32)



# =============================================================================
# HEATMAP OVERLAY
# =============================================================================

def overlay_heatmap(
    original_image: Image.Image,
    heatmap: np.ndarray,
    alpha: float = 0.4,
) -> Image.Image:
    """Overlay a Grad-CAM heatmap onto an image."""

    # Convert heatmap to 0-255 range safely
    clean_heatmap = np.nan_to_num(heatmap, nan=0.0, posinf=1.0, neginf=0.0)
    heatmap_uint8 = np.uint8(255 * np.clip(clean_heatmap, 0.0, 1.0))

    # Apply JET colormap
    colormap = matplotlib.colormaps["jet"]

    colored_heatmap = colormap(np.arange(256))[:, :3]

    colored_heatmap = colored_heatmap[heatmap_uint8]

    heatmap_image = Image.fromarray(
        np.uint8(colored_heatmap * 255)
    )

    heatmap_image = heatmap_image.resize(
        original_image.size,
        resample=Image.Resampling.BICUBIC,
    )

    blended = Image.blend(
        original_image.convert("RGB"),
        heatmap_image,
        alpha,
    )

    return blended


# =============================================================================
# IMAGE CONVERSION UTILITIES
# =============================================================================

def array_to_image(array: np.ndarray) -> Image.Image:
    """Convert a NumPy array to a PIL image."""

    if array.dtype != np.uint8:
        array = (
            np.clip(array, 0, 1) * 255
        ).astype(np.uint8)

    return Image.fromarray(array)


def image_to_array(image: Image.Image) -> np.ndarray:
    """Convert a PIL image to a NumPy array."""

    return np.asarray(image)


# =============================================================================
# FILE UTILITIES
# =============================================================================

def save_gradcam(
    image: Image.Image,
    output_path: str | Path,
) -> Path:
    """Save a Grad-CAM visualization to disk."""

    output_path = Path(output_path)

    ensure_directory(output_path.parent)

    image.save(output_path)

    logger.info(
        "Grad-CAM saved to: %s",
        output_path,
    )

    return output_path


# =============================================================================
# GRADCAM WRAPPER CLASS
# =============================================================================
class GradCAM:
    """High-level Grad-CAM helper for repeated use with a model."""

    def __init__(
        self,
        model: Model,
        last_conv_layer_name: str | None = None,
    ) -> None:

        self.model = model

        self.last_conv_layer_name = (
            last_conv_layer_name
            or LAST_CONV_LAYER_NAME
            or find_last_conv_layer(model)
        )

    def generate_heatmap(
        self,
        image: np.ndarray,
        class_index: int | None = None,
    ) -> np.ndarray:
        """Generate a Grad-CAM heatmap."""

        return generate_heatmap(
            model=self.model,
            image=image,
            last_conv_layer_name=self.last_conv_layer_name,
            class_index=class_index,
        )

    def overlay(
        self,
        original_image: Image.Image,
        heatmap: np.ndarray,
        alpha: float = 0.4,
    ) -> Image.Image:
        """Overlay a heatmap on an image."""

        return overlay_heatmap(
            original_image=original_image,
            heatmap=heatmap,
            alpha=alpha,
        )

    def generate_overlay(
        self,
        original_image: Image.Image,
        preprocessed_image: np.ndarray,
        alpha: float = 0.4,
        class_index: int | None = None,
    ) -> Image.Image:
        """Generate heatmap and overlay in one step."""

        heatmap = self.generate_heatmap(
            preprocessed_image,
            class_index=class_index,
        )

        return self.overlay(
            original_image=original_image,
            heatmap=heatmap,
            alpha=alpha,
        )


# =============================================================================
# PUBLIC EXPORTS
# =============================================================================

__all__ = [
    "GradCAM",
    "array_to_image",
    "find_last_conv_layer",
    "generate_heatmap",
    "image_to_array",
    "overlay_heatmap",
    "save_gradcam",
    "validate_gradcam_enabled",
]

# =============================================================================
# DEVELOPMENT SELF-TEST
# =============================================================================

if __name__ == "__main__":
    logger.info("Grad-CAM module loaded successfully.")

    # Simple overlay smoke test
    test_image = Image.new("RGB", (224, 224), color="white")

    dummy_heatmap = np.random.rand(224, 224).astype(np.float32)

    overlay = overlay_heatmap(test_image, dummy_heatmap)

    print("Overlay size:", overlay.size)

    logger.info("Grad-CAM self-test completed successfully.")
    

