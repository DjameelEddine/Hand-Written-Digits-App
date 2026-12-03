"""Train a small stand-in model and save it as models/CNN.pkl.

The stand-in is a neural net trained on printed digits plus the
scikit-learn handwritten digits. Replace the file with your own CNN
when you have it: same predict / predict_proba interface, inputs of
shape (n, 784), pixels 0–1, white on black.

Usage (from the backend folder):

    python train_demo_model.py
    python train_demo_model.py --force
"""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
import joblib

import checker

FONT_PATHS = [
    "/usr/share/fonts/truetype/lato/Lato-Regular.ttf",
    "/usr/share/fonts/truetype/lato/Lato-Bold.ttf",
    "/usr/share/fonts/truetype/lato/Lato-Black.ttf",
    "/usr/share/fonts/truetype/gentium/Gentium-R.ttf",
]


def _render_printed(digit: int, rng: np.random.Generator) -> Image.Image:
    canvas = Image.new("L", (280, 280), 0)
    font = ImageFont.truetype(str(rng.choice(FONT_PATHS)), int(rng.integers(120, 210)))
    draw = ImageDraw.Draw(canvas)
    text = str(digit)
    box = draw.textbbox((0, 0), text, font=font)
    width = box[2] - box[0]
    height = box[3] - box[1]
    x = (280 - width) / 2 - box[0] + int(rng.integers(-24, 25))
    y = (280 - height) / 2 - box[1] + int(rng.integers(-24, 25))
    draw.text((x, y), text, fill=255, font=font)
    angle = float(rng.uniform(-16, 16))
    canvas = canvas.rotate(angle, resample=Image.Resampling.BICUBIC, fillcolor=0)
    if rng.random() < 0.3:
        canvas = canvas.filter(ImageFilter.GaussianBlur(radius=0.8))
    return canvas


def _stroke_digit(digit: int, rng: np.random.Generator) -> Image.Image:
    """A white stroke on black, close to what the drawing pad produces."""
    canvas = Image.new("L", (280, 280), 0)
    draw = ImageDraw.Draw(canvas)
    width = int(rng.integers(18, 34))
    origin_x = float(rng.integers(30, 70))
    origin_y = float(rng.integers(24, 64))
    size = float(rng.integers(140, 200))

    def point(x, y):
        return (
            origin_x + x * size + float(rng.uniform(-4, 4)),
            origin_y + y * size + float(rng.uniform(-4, 4)),
        )

    def line(points):
        draw.line([point(*xy) for xy in points], fill=255, width=width, joint="curve")

    def ellipse(box):
        left, top = point(box[0], box[1])
        right, bottom = point(box[2], box[3])
        draw.ellipse(
            (min(left, right), min(top, bottom), max(left, right), max(top, bottom)),
            outline=255,
            width=width,
        )

    if digit == 0:
        ellipse((0.12, 0.04, 0.88, 0.96))
    elif digit == 1:
        line([(0.42, 0.18), (0.56, 0.04), (0.52, 0.96)])
    elif digit == 2:
        line([(0.18, 0.28), (0.42, 0.06), (0.78, 0.18), (0.62, 0.48), (0.16, 0.92), (0.86, 0.92)])
    elif digit == 3:
        line([(0.18, 0.16), (0.78, 0.08), (0.42, 0.42), (0.82, 0.62), (0.7, 0.96), (0.16, 0.84)])
    elif digit == 4:
        line([(0.72, 0.02), (0.72, 0.98)])
        line([(0.16, 0.18), (0.18, 0.58), (0.92, 0.56)])
    elif digit == 5:
        line([(0.8, 0.1), (0.22, 0.08), (0.18, 0.46), (0.7, 0.42), (0.86, 0.68), (0.62, 0.96), (0.16, 0.86)])
    elif digit == 6:
        line([(0.72, 0.16), (0.4, 0.04), (0.16, 0.36), (0.22, 0.72), (0.55, 0.96), (0.84, 0.74), (0.7, 0.5), (0.28, 0.56)])
    elif digit == 7:
        line([(0.12, 0.1), (0.88, 0.08), (0.34, 0.98)])
    elif digit == 8:
        ellipse((0.18, 0.02, 0.82, 0.48))
        ellipse((0.14, 0.46, 0.86, 0.98))
    else:
        ellipse((0.16, 0.02, 0.84, 0.52))
        line([(0.7, 0.4), (0.78, 0.7), (0.48, 0.98)])

    angle = float(rng.uniform(-14, 14))
    return canvas.rotate(angle, resample=Image.Resampling.BICUBIC, fillcolor=0)


def _render_sklearn_digit(image8: np.ndarray) -> Image.Image:
    scaled = (image8 / 16.0 * 255.0).astype(np.uint8)
    glyph = Image.fromarray(scaled, mode="L").resize((150, 150), Image.Resampling.NEAREST)
    canvas = Image.new("L", (280, 280), 0)
    canvas.paste(glyph, (65, 65))
    return canvas


def build_samples():
    rng = np.random.default_rng(0)
    missing = [path for path in FONT_PATHS if not Path(path).exists()]
    if missing:
        raise SystemExit("Missing fonts:\n" + "\n".join(missing))

    vectors = []
    labels = []
    for digit in range(10):
        for _ in range(80):
            image = _render_printed(digit, rng)
            vectors.append(checker.vector_from_image(image))
            labels.append(digit)
        for _ in range(60):
            image = _stroke_digit(digit, rng)
            vectors.append(checker.vector_from_image(image))
            labels.append(digit)

    sklearn_digits = load_digits()
    for image8, label in zip(sklearn_digits.images, sklearn_digits.target):
        vectors.append(checker.vector_from_image(_render_sklearn_digit(image8)))
        labels.append(int(label))

    return np.stack(vectors), np.array(labels)


def main():
    parser = argparse.ArgumentParser(description="Train the demo digit checker.")
    parser.add_argument("--force", action="store_true", help="overwrite models/CNN.pkl")
    args = parser.parse_args()

    destination = checker.MODEL_PATH
    if destination.exists() and not args.force:
        raise SystemExit(f"{destination} already exists. Pass --force to replace it.")

    features, labels = build_samples()
    x_train, x_test, y_train, y_test = train_test_split(
        features, labels, test_size=0.2, random_state=0, stratify=labels
    )
    model = Pipeline(
        [
            ("scale", StandardScaler()),
            (
                "mlp",
                MLPClassifier(
                    hidden_layer_sizes=(64,),
                    max_iter=80,
                    random_state=0,
                ),
            ),
        ]
    )
    model.fit(x_train, y_train)
    accuracy = model.score(x_test, y_test)
    destination.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, destination)
    print(f"Holdout accuracy: {accuracy:.3f}")
    print(f"Saved {destination}")


if __name__ == "__main__":
    main()
