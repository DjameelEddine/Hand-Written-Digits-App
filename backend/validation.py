"""Validate a submitted drawing before it is stored.

Two cheap guards:

- InvalidImage: the uploaded bytes are not a readable image.
- EmptyDrawing: the canvas has no real stroke.

A valid drawing raises nothing; the caller stores it as-is.
"""

import io
import logging

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

MIN_INK_PIXELS = 800
INK_THRESHOLD = 40


class EmptyDrawing(Exception):
    """The canvas has no real stroke."""


class InvalidImage(Exception):
    """The uploaded bytes are not an image."""


def has_ink(image: Image.Image) -> bool:
    gray = image.convert("L")
    pixels = np.asarray(gray, dtype=np.uint8)
    return int((pixels > INK_THRESHOLD).sum()) >= MIN_INK_PIXELS


def validate(raw: bytes) -> None:
    """Raise InvalidImage or EmptyDrawing when the bytes are not a drawing."""
    try:
        image = Image.open(io.BytesIO(raw))
        image.load()
    except Exception as exc:
        raise InvalidImage() from exc
    if not has_ink(image):
        raise EmptyDrawing()
