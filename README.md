# Digits

A small web app for collecting handwritten digits. Each person draws 0 through 9, a checker model reviews the stroke, and every saved digit adds 1 DA toward a shared goal of 10 000 DA.

```
frontend/     Vue drawing page (HTML, CSS, JavaScript)
backend/      FastAPI service, CNN.keras, saved images, DA totals
```

The page and the API are started together, from one address, so the same link works on a laptop and on a phone.

## Run

From the project folder:

```bash
./run.sh
```

The first run creates `backend/.venv` and installs the Python packages (including TensorFlow/Keras). Then open:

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

## The 10 000 DA goal

- Each saved digit adds 1 DA, including flagged ones.
- One browser can add at most 100 DA. After that, further digits are saved and the shared total stays put.
- The browser is remembered in local storage, so several phones on the same Wi-Fi each have their own 100 DA cap.
- Totals are kept in `backend/data/contributions.db`.

## Your own CNN

`backend/models/CNN.keras` is loaded with `tensorflow.keras.models.load_model`. It is a 10-class CNN whose input is a single 28×28 grayscale image and whose output is a 10-way softmax.

The server crops the ink from the drawing, centers it, resizes it to 28×28, scales pixels to 0–1, and reshapes to `(1, 28, 28, 1)` before prediction.

A drawing is flagged when the predicted digit is not the requested one, or when the top probability is below 0.5 (`CONFIDENCE_THRESHOLD` in `backend/checker.py`).

Restart the server after replacing the file.
