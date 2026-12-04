"""Load CNN.keras and decide whether a drawing matches the requested digit.

The model is a Keras CNN saved as a .keras file. Its input is a single
28×28 grayscale image, so the flat (784,) vector is reshaped to
(1, 28, 28, 1) before prediction. The output is a 10-way softmax.

Drop your trained file at backend/models/CNN.keras. If the Keras backend
is missing or the file cannot be read, drawings are saved and flagged.
"""

import io
import logging
import os
from pathlib import Path

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent
MODEL_PATH = Path(os.environ.get("MODEL_PATH", ROOT / "models" / "CNN.keras"))

IMAGE_SIZE = 28
MIN_INK_PIXELS = 800
INK_THRESHOLD = 40
# A match below this confidence is treated as "not detected".
CONFIDENCE_THRESHOLD = 0.5

_model = None
_load_error = None


class EmptyDrawing(Exception):
    """The canvas has no real stroke."""


class InvalidImage(Exception):
    """The uploaded bytes are not an image."""


def load_model():
    """Load the checker once. A missing file or backend does not stop the app."""
    global _model, _load_error
    if not MODEL_PATH.exists():
        _model = None
        _load_error = "missing"
        logger.warning("No model at %s. Drawings will be saved and flagged.", MODEL_PATH)
        return
    try:
        from tensorflow import keras

        _model = keras.models.load_model(MODEL_PATH, compile=False)
        _load_error = None
        logger.info("Loaded digit checker from %s", MODEL_PATH)
    except Exception:
        _model = None
        _load_error = "broken"
        logger.exception("Could not load %s", MODEL_PATH)


def model_loaded():
    return _model is not None


def vector_from_image(image: Image.Image) -> np.ndarray:
    """Crop the ink, center it, and return a flat 28×28 vector in 0–1."""
    gray = image.convert("L")
    pixels = np.asarray(gray, dtype=np.uint8)
    ink = pixels > INK_THRESHOLD
    if int(ink.sum()) < MIN_INK_PIXELS:
        raise EmptyDrawing()

    ys, xs = np.nonzero(ink)
    pad = max(4, int(round(0.08 * max(pixels.shape))))
    y0 = max(0, int(ys.min()) - pad)
    y1 = min(pixels.shape[0], int(ys.max()) + pad + 1)
    x0 = max(0, int(xs.min()) - pad)
    x1 = min(pixels.shape[1], int(xs.max()) + pad + 1)
    crop = pixels[y0:y1, x0:x1]

    side = max(crop.shape)
    square = np.zeros((side, side), dtype=np.uint8)
    square[
        (side - crop.shape[0]) // 2 : (side - crop.shape[0]) // 2 + crop.shape[0],
        (side - crop.shape[1]) // 2 : (side - crop.shape[1]) // 2 + crop.shape[1],
    ] = crop

    margin = max(2, int(round(side * 0.18)))
    framed = np.zeros((side + 2 * margin, side + 2 * margin), dtype=np.uint8)
    framed[margin : margin + side, margin : margin + side] = square
    small = Image.fromarray(framed, mode="L").resize(
        (IMAGE_SIZE, IMAGE_SIZE), Image.Resampling.LANCZOS
    )
    return np.asarray(small, dtype=np.float32).reshape(-1) / 255.0


def inspect(raw: bytes, label: int) -> dict:
    """Run the checker. Always returns a decision; never raises for a bad model."""
    try:
        image = Image.open(io.BytesIO(raw))
        image.load()
    except Exception as exc:
        raise InvalidImage() from exc

    vector = vector_from_image(image)
    if _model is None:
        reason = "model_unavailable" if _load_error == "missing" else "model_error"
        return {
            "predicted": None,
            "confidence": None,
            "flagged": True,
            "flag_reason": reason,
        }

    sample = vector.reshape(1, IMAGE_SIZE, IMAGE_SIZE, 1)
    try:
        probabilities = np.asarray(_model.predict(sample, verbose=0))[0]
        predicted = int(np.argmax(probabilities))
        confidence = float(np.max(probabilities))
    except Exception:
        logger.exception("Digit checker failed")
        return {
            "predicted": None,
            "confidence": None,
            "flagged": True,
            "flag_reason": "model_error",
        }

    if predicted != label:
        reason = "mismatch"
    elif confidence is not None and confidence < CONFIDENCE_THRESHOLD:
        reason = "low_confidence"
    else:
        reason = None

    return {
        "predicted": predicted,
        "confidence": confidence,
        "flagged": reason is not None,
        "flag_reason": reason,
    }
