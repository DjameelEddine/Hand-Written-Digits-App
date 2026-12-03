# Digits

A small web app for collecting handwritten digits. Each person draws 0 through 9, a checker model reviews the stroke, and every saved digit adds 1 DA toward a shared goal of 5 000 DA.

```
frontend/     Vue drawing page (HTML, CSS, JavaScript)
backend/      FastAPI service, CNN.pkl, saved images, DA totals
```

The page and the API are started together, from one address, so the same link works on a laptop and on a phone.

## Run

From the project folder:

```bash
./run.sh
```

The first run creates `backend/.venv`, installs the Python packages, and trains a demo checker if `backend/models/CNN.pkl` is not there yet. Then open:

```text
http://127.0.0.1:8000
```

On a phone connected to the same network, open `http://<this-computer-ip>:8000`.

## How a drawing is stored

Each accepted stroke becomes a PNG under `backend/dataset/images/<digit>/`.

- `3/a1b2….png` — the checker agreed with the requested digit
- `3/flagged_a1b2….png` — the checker disagreed, or was not confident enough

`backend/dataset/metadata.jsonl` has one JSON line per drawing, including `label`, `predicted`, `confidence`, `flagged`, and `flag_reason`. Flagged samples stay in the dataset. To count them:

```bash
cd backend
.venv/bin/python dataset_summary.py
```

A drawing that is almost empty is refused and does not add 1 DA.

## The 5 000 DA goal

- Each saved digit adds 1 DA, including flagged ones.
- One browser can add at most 100 DA. After that, further digits are saved and the shared total stays put.
- The browser is remembered in local storage, so several phones on the same Wi-Fi each have their own 100 DA cap.
- Totals are kept in `backend/data/contributions.db`.

## Your own CNN

`backend/models/CNN.pkl` is loaded with joblib. It needs:

- `predict(X)` returning the digit
- `predict_proba(X)` optional, used for the confidence check

`X` has shape `(n, 784)`: a 28×28 grayscale image, row by row, white digit on black, pixels from 0 to 1. The server crops the ink and resizes it before calling the model.

A drawing is flagged when the predicted digit is not the requested one, or when the top probability is below 0.5 (`CONFIDENCE_THRESHOLD` in `backend/checker.py`).

The included file is only a demo network (printed digits, simple strokes, and scikit-learn’s small handwritten set). Freehand strokes can still be flagged until you replace it. To rebuild the demo:

```bash
cd backend
.venv/bin/python train_demo_model.py --force
```

Example wrapper if your network is not already scikit-learn compatible:

```python
import joblib
import numpy as np

class CNNWrapper:
    def __init__(self, network):
        self.network = network

    def predict(self, samples):
        probabilities = self.predict_proba(samples)
        return probabilities.argmax(axis=1)

    def predict_proba(self, samples):
        batch = samples.reshape(-1, 1, 28, 28)
        return np.asarray(self.network.probabilities(batch))

joblib.dump(CNNWrapper(trained_network), "models/CNN.pkl")
```

Restart the server after replacing the file.
