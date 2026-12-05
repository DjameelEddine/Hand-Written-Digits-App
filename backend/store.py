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
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

import storage

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data"))
DATASET_DIR = Path(os.environ.get("DATASET_DIR", ROOT / "dataset"))

GOAL_DA = 10000
USER_CAP_DA = 100

_LOCK = threading.Lock()
_DB_PATH = DATA_DIR / "contributions.db"
_EXPORTED_PATH = DATA_DIR / "exported.json"

# Keys under which the shared database and the export marker are mirrored to
# object storage, so the totals and export history survive free-tier restarts.
_STATE_DB_KEY = "state/contributions.db"
_STATE_EXPORTED_KEY = "state/exported.json"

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
    _restore_state()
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
    _persist_state()


def _restore_state():
    """Restore the shared DB and export marker from object storage.

    Only used when the local files are missing, which is the case on a
    free-tier host whose disk was wiped between deploys.
    """
    if not storage.enabled():
        return
    if not _DB_PATH.exists() and storage.exists(_STATE_DB_KEY):
        data = storage.get(_STATE_DB_KEY)
        if data:
            _DB_PATH.write_bytes(data)
    if not _EXPORTED_PATH.exists() and storage.exists(_STATE_EXPORTED_KEY):
        data = storage.get(_STATE_EXPORTED_KEY)
        if data:
            _EXPORTED_PATH.write_bytes(data)


def _persist_state():
    """Mirror the shared DB and export marker to object storage."""
    if not storage.enabled():
        return
    if _DB_PATH.exists():
        storage.put(_STATE_DB_KEY, _DB_PATH.read_bytes())
    if _EXPORTED_PATH.exists():
        storage.put(_STATE_EXPORTED_KEY, _EXPORTED_PATH.read_bytes())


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

        if storage.enabled():
            storage.put(relative.as_posix(), png)
            storage.put(f"metadata/{sample_id}.json", json.dumps(record).encode("utf-8"))

        with _connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT da FROM contributors WHERE contributor = ?", (contributor,)
            ).fetchone()
            current = int(row["da"]) if row else 0
            total_row = conn.execute("SELECT da FROM totals WHERE id = 1").fetchone()
            global_before = int(total_row["da"]) if total_row else 0
            # Award 1 DA only while the user is under their cap and the shared
            # goal has not yet reached 10 000 DA. Digits are still saved either way.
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

        # Mirror the updated totals so they survive a restart / redeploy.
        _persist_state()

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


def _load_exported() -> set[str]:
    if _EXPORTED_PATH.exists():
        try:
            return set(json.loads(_EXPORTED_PATH.read_text(encoding="utf-8")))
        except Exception:
            pass
    return set()


def export_archive(include_all: bool = False) -> bytes:
    """Zip the collected images.

    By default only images that were never exported before are included,
    so downloading the archive again does not duplicate data. Pass
    include_all=True to get a full copy without touching the marker.
    When R2 storage is enabled the images are read from the bucket, so the
    archive survives free-tier restarts.
    """
    if storage.enabled():
        return _export_from_storage(include_all)
    exported = set() if include_all else _load_exported()
    images = sorted((DATASET_DIR / "images").rglob("*.png"))
    chosen = [
        path
        for path in images
        if include_all or path.relative_to(DATASET_DIR).as_posix() not in exported
    ]
    included = {path.relative_to(DATASET_DIR).as_posix() for path in chosen}

    lines = []
    metadata = DATASET_DIR / "metadata.jsonl"
    if metadata.exists():
        for line in metadata.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except Exception:
                continue
            if include_all or record.get("file") in included:
                lines.append(line)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in chosen:
            archive.write(path, path.relative_to(DATASET_DIR).as_posix())
        if lines:
            archive.writestr("metadata.jsonl", "\n".join(lines) + "\n")

    if not include_all:
        _store_exported(exported | included)
    return buffer.getvalue()


def _store_exported(names: set[str]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    _EXPORTED_PATH.write_text(json.dumps(sorted(names)), encoding="utf-8")
    if storage.enabled():
        storage.put(_STATE_EXPORTED_KEY, _EXPORTED_PATH.read_bytes())


def _export_from_storage(include_all: bool) -> bytes:
    exported = set() if include_all else _load_exported()
    image_keys = [k for k in storage.list_keys("images/") if k.endswith(".png")]
    chosen = [k for k in image_keys if include_all or k not in exported]
    included = set(chosen)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for key in chosen:
            data = storage.get(key)
            if data is not None:
                archive.writestr(key, data)
        lines = []
        for key in storage.list_keys("metadata/"):
            data = storage.get(key)
            if data is None:
                continue
            record = json.loads(data)
            if include_all or record.get("file") in included:
                lines.append(json.dumps(record))
        if lines:
            archive.writestr("metadata.jsonl", "\n".join(lines) + "\n")

    if not include_all:
        _store_exported(exported | included)
    return buffer.getvalue()


def stats() -> dict:
    """Image count and total size, from R2 when enabled, else local disk."""
    if storage.enabled():
        images = [o for o in storage.list_objects("images/") if o["key"].endswith(".png")]
        return {
            "storage": "r2",
            "images": len(images),
            "bytes": sum(o["size"] for o in images),
        }
    files = list((DATASET_DIR / "images").rglob("*.png"))
    return {
        "storage": "local",
        "images": len(files),
        "bytes": sum(path.stat().st_size for path in files),
    }
