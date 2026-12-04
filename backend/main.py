"""Digit collection API.

Run from this folder:

    uvicorn main:app --host 0.0.0.0 --port 8000

The frontend folder is served from the same process, so a phone and a
laptop can both open http://<this-machine>:8000.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import checker
import store

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    store.init()
    checker.load_model()
    yield


app = FastAPI(title="Digit collection", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class DigitRequest(BaseModel):
    label: int = Field(ge=0, le=9)
    image: str = Field(min_length=32, max_length=4_000_000)


def _contributor(request: Request) -> str:
    host = request.client.host if request.client else None
    return store.contributor_key(request.headers.get("x-contributor-id"), host)


def _decode_image(payload: str) -> bytes:
    import base64

    encoded = payload.strip()
    if encoded.startswith("data:"):
        if "," not in encoded:
            raise checker.InvalidImage()
        encoded = encoded.split(",", 1)[1]
    try:
        raw = base64.b64decode(encoded, validate=True)
    except Exception as exc:
        raise checker.InvalidImage() from exc
    if not raw or len(raw) > 3_000_000:
        raise checker.InvalidImage()
    return raw


@app.get("/api/progress")
def read_progress(request: Request):
    body = store.progress(_contributor(request))
    body["model_loaded"] = checker.model_loaded()
    return body


@app.post("/api/digits")
async def add_digit(body: DigitRequest, request: Request):
    try:
        raw = _decode_image(body.image)
        verdict = await asyncio.to_thread(checker.inspect, raw, body.label)
    except checker.EmptyDrawing:
        raise HTTPException(status_code=400, detail="Draw the digit before continuing.")
    except checker.InvalidImage:
        raise HTTPException(status_code=400, detail="The drawing could not be read.")
    return store.save_digit(_contributor(request), body.label, raw, verdict)


@app.get("/api/health")
def health():
    return {"ok": True, "model_loaded": checker.model_loaded()}


@app.get("/api/export")
def export_dataset(all: int = 0):
    """Download the collected images as a zip.

    Each image is included at most once: a repeated download only returns
    the drawings added since the last export. Add ?all=1 for a full copy.
    """
    data = store.export_archive(include_all=bool(all))
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="digits-dataset.zip"'},
    )


@app.get("/api/stats")
def dataset_stats():
    """Image count and total size (R2 when configured, else local disk)."""
    return store.stats()


app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
