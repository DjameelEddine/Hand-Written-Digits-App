"""Save drawings and the shared DA totals.

Images live in dataset/images/<digit>/. A file whose name starts with
flagged_ was not accepted by the checker. The same fact is stored on
every line of dataset/metadata.jsonl.

The 100 DA cap is per browser id (header X-Contributor-Id). When that
header is missing, the cap falls back to a hash of the client IP.
"""

import hashlib
import io
import json
import os
import re
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data"))
DATASET_DIR = Path(os.environ.get("DATASET_DIR", ROOT / "dataset"))

GOAL_DA = 5000
USER_CAP_DA = 100

_LOCK = threading.Lock()
_DB_PATH = DATA_DIR / "contributions.db"

UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


def contributor_key(header_value: str | None, host: str | None) -> str:
    if header_value and UUID_RE.match(header_value.strip()):
        return "browser:" + header_value.strip().lower()
    raw = host or "unknown"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return "ip:" + digest


def init():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    images = DATASET_DIR / "images"
    for digit in range(10):
        (images / str(digit)).mkdir(parents=True, exist_ok=True)
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS contributors (
                contributor TEXT PRIMARY KEY,
                da INTEGER NOT NULL DEFAULT 0,
                digits INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS totals (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                da INTEGER NOT NULL DEFAULT 0
            );
            INSERT OR IGNORE INTO totals (id, da) VALUES (1, 0);
            """
        )


def _connect():
    conn = sqlite3.connect(_DB_PATH, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def progress(contributor: str) -> dict:
    with _LOCK, _connect() as conn:
        total = conn.execute("SELECT da FROM totals WHERE id = 1").fetchone()
        row = conn.execute(
            "SELECT da FROM contributors WHERE contributor = ?", (contributor,)
        ).fetchone()
    return {
        "goal": GOAL_DA,
        "global_da": min(GOAL_DA, int(total["da"] if total else 0)),
        "user_da": int(row["da"] if row else 0),
        "user_cap": USER_CAP_DA,
    }


def save_digit(contributor: str, label: int, raw: bytes, verdict: dict) -> dict:
    """Write the PNG and metadata, then award 1 DA when the user is under the cap."""
    image = Image.open(io.BytesIO(raw))
    image.load()
    image = image.convert("RGB")
    image.thumbnail((1024, 1024))

    sample_id = uuid.uuid4().hex
    flagged = bool(verdict["flagged"])
    filename = f"{'flagged_' if flagged else ''}{sample_id}.png"
    relative = Path("images") / str(label) / filename
    destination = DATASET_DIR / relative

    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    png = buffer.getvalue()

    record = {
        "id": sample_id,
        "file": relative.as_posix(),
        "label": label,
        "predicted": verdict["predicted"],
        "confidence": verdict["confidence"],
        "flagged": flagged,
        "flag_reason": verdict["flag_reason"],
        "contributor": contributor,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    with _LOCK:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(png)
        with (DATASET_DIR / "metadata.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")

        with _connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT da FROM contributors WHERE contributor = ?", (contributor,)
            ).fetchone()
            current = int(row["da"]) if row else 0
            total_row = conn.execute("SELECT da FROM totals WHERE id = 1").fetchone()
            global_before = int(total_row["da"]) if total_row else 0
            # Award 1 DA only while the user is under their cap and the shared
            # goal has not yet reached 5 000 DA. Digits are still saved either way.
            awarded = 1 if (current < USER_CAP_DA and global_before < GOAL_DA) else 0
            conn.execute(
                """
                INSERT INTO contributors (contributor, da, digits)
                VALUES (?, ?, 1)
                ON CONFLICT(contributor) DO UPDATE SET
                    da = excluded.da,
                    digits = contributors.digits + 1
                """,
                (contributor, current + awarded),
            )
            if awarded:
                conn.execute("UPDATE totals SET da = da + 1 WHERE id = 1")
            user_da = current + awarded
            global_da = min(GOAL_DA, global_before + awarded)
            conn.commit()

    return {
        "id": sample_id,
        "label": label,
        "predicted": verdict["predicted"],
        "confidence": verdict["confidence"],
        "flagged": flagged,
        "flag_reason": verdict["flag_reason"],
        "da_awarded": awarded,
        "user_da": user_da,
        "user_cap": USER_CAP_DA,
        "global_da": global_da,
        "goal": GOAL_DA,
    }
