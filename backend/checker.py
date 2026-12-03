"""Load CNN.pkl and decide whether a drawing matches the requested digit.

The pickle can be any object with a scikit-learn style interface:

    predict(X) -> labels
    predict_proba(X) -> probabilities   (optional)

X is a float array of shape (n, 784): a 28×28 image, row by row,
white strokes on a black background, pixels scaled to 0–1.

Drop your trained file at backend/models/CNN.pkl. Until then, the
demo file produced by train_demo_model.py keeps the app usable.
"""

import io
import logging
import os
from pathlib import Path

import joblib
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent
MODEL_PATH = Path(os.environ.get("MODEL_PATH", ROOT / "models" / "CNN.pkl"))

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
    """Load the checker once. A missing file does not stop the app."""
    global _model, _load_error
    if not MODEL_PATH.exists():
        _model = None
        _load_error = "missing"
        logger.warning("No model at %s. Drawings will be saved and flagged.", MODEL_PATH)
        return
    try:
        loaded = joblib.load(MODEL_PATH)
        if isinstance(loaded, dict) and "model" in loaded:
            loaded = loaded["model"]
        _model = loaded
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

    sample = vector.reshape(1, -1)
    try:
        predicted = int(_model.predict(sample)[0])
        confidence = None
        if hasattr(_model, "predict_proba"):
            confidence = float(np.max(_model.predict_proba(sample)[0]))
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
