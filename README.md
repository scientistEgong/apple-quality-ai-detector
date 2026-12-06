# Apple Quality AI

AI powered image classification system for screening fresh and formalin-mixed apples using TensorFlow/Keras, FastAPI, and Streamlit.

## Overview

AppleGuard AI classifies an uploaded apple image as **Fresh** or **Formalin-mixed**. The repository includes six Keras model files. The app can run an image through each registered model, display the results side by side, and let you choose which model to use for future predictions.

This application is intended for food safety screening, research, education, and demonstration. Image predictions are not laboratory confirmation of formalin contamination.

## Features

- Single image prediction with class probabilities and confidence.
- Comparison of all available registered models on the same image.
- Selection of an active model from the sidebar or comparison results.
- Grad-CAM visualization and downloadable prediction reports.
- FastAPI backend with local inference fallback from the Streamlit app.

## Registered models

| App model name | File | Recorded metrics |
|---|---|---|
| Custom CNN | `apple_quality_cnn_best.keras` | Test accuracy 98.42%, precision 99.71%, recall 98.12%, F1 98.90% |
| Transfer Learning | `apple_quality_tl_best.keras` | Test accuracy 85.61%, precision 90.48%, recall 89.57%, F1 90.02% |
| Fine-Tuned MobileNetV3 | `apple_quality_tl_finetuned_best.keras` | Test accuracy 87.92%, precision 93.76%, recall 89.28%, F1 91.46% |
| Apple Quality Detector | `apple_quality_detector.keras` | Test accuracy 87.92%, precision 93.76%, recall 89.28%, F1 91.46% |
| Best Apple CNN | `best_apple_cnn.keras` | Validation accuracy 98.14% (test metrics not recorded) |
| Apple Formalin Classifier | `apple_formalin_classifier.keras` | Validation accuracy 98.14% (test metrics not recorded) |

The app's comparison page shows each model's prediction, confidence, and inference time. Enable **Compare all registered models** on the **Apple Quality Detection** page and upload an image. Use the selector shown below the comparison table to make a successful model the active model for future predictions. You can also change the active model at any time in the sidebar.

Confidence measures a model's certainty for one image; it does not establish which model is most accurate. For an objective comparison, run every model on the same labeled holdout dataset and compare accuracy, precision, recall, and F1. “Not recorded” means verified evaluation metrics are not currently configured for that checkpoint. A model file may appear as unavailable if the file is missing, or as an error in the comparison if it cannot be loaded or produce a supported binary output.

## Project structure

```text
api/       FastAPI service and API client
app/       Streamlit UI and components
models/    Keras model files
notebook/  Training and analysis notebooks
src/       Configuration, preprocessing, inference, reports, and Grad-CAM
run.py     Application launcher
```

## Installation

```bash
git clone <repository-url>
cd apple-quality-ai-detector
python -m venv .venv
```

Activate the environment (`.venv\Scripts\activate` on Windows, or `source .venv/bin/activate` on macOS/Linux), then install dependencies:

```bash
pip install -r requirements.txt
```

## Usage

Start the API and Streamlit app together:

```bash
python run.py all
```

Open the Streamlit URL printed in the terminal (typically `http://localhost:8501`). The services can also be started separately with `python run.py api` and `python run.py app`. Set `APPLEGUARD_API_URL` to use a remote backend; if the backend is unavailable, the app uses local inference.

The training and evaluation workflow is documented in the notebooks under `notebook/`.

## Technologies

Python, TensorFlow/Keras, NumPy, Pillow, FastAPI, Streamlit, scikit-learn, and Jupyter.

## License

MIT. See [LICENSE](LICENSE).
