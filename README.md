# Digits

A small web app for collecting handwritten digits. Each person draws 0 through 9 and every saved digit adds 1 DA toward a shared goal of 10 000 DA.

```
frontend/     Vue drawing page (HTML, CSS, JavaScript)
backend/      FastAPI service, saved images, DA totals
```

The page and the API are started together, from one address, so the same link works on a laptop and on a phone.

## Run

From the project folder:

```bash
./run.sh
```

The first run creates `backend/.venv` and installs the Python packages. Then open:

```text
http://127.0.0.1:8000
```

On a phone connected to the same network, open `http://<this-computer-ip>:8000`.

## How a drawing is stored

Each accepted stroke becomes a PNG under `backend/dataset/images/<digit>/`, named `a1b2….png`.

`backend/dataset/metadata.jsonl` has one JSON line per drawing with `id`, `file`, `label`, `contributor`, and `created_at`. To count the saved drawings:

```bash
cd backend
.venv/bin/python dataset_summary.py
```

A drawing that is almost empty is refused and does not add 1 DA.

## The 10 000 DA goal

- Each saved digit adds 1 DA.
- One browser can add at most 100 DA. After that, further digits are saved and the shared total stays put.
- The browser is remembered in local storage, so several phones on the same Wi-Fi each have their own 100 DA cap.
- Totals are kept in `backend/data/contributions.db`.

## Staying awake on Render

Render free web services sleep after 15 minutes without traffic, so the first visit afterwards waits about a minute. `.github/workflows/keep-alive.yml` pings `/api/health` every 10 minutes to keep it warm. Set the deployed URL in that file (the `SITE_URL` value), keep the workflow on the default branch, and nothing else is needed. Note that GitHub pauses scheduled workflows after 60 days with no repo activity.

