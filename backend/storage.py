"""Optional S3-compatible object storage (Cloudflare R2, Backblaze B2, ...).

Enabled only when the S3_* environment variables are set; otherwise every
function is a no-op and the app relies solely on the local dataset folder.
"""

import logging
import os
import threading

logger = logging.getLogger(__name__)

_ENDPOINT = os.environ.get("S3_ENDPOINT")
if _ENDPOINT and not _ENDPOINT.startswith(("http://", "https://")):
    _ENDPOINT = "https://" + _ENDPOINT
_BUCKET = os.environ.get("S3_BUCKET")
_ACCESS_KEY = os.environ.get("S3_ACCESS_KEY_ID")
_SECRET_KEY = os.environ.get("S3_SECRET_ACCESS_KEY")
_REGION = os.environ.get("S3_REGION", "auto")
_PATH_STYLE = os.environ.get("S3_FORCE_PATH_STYLE", "").lower() in ("1", "true", "yes")
_lock = threading.Lock()
_client = None


def enabled() -> bool:
    return bool(_ENDPOINT and _BUCKET and _ACCESS_KEY and _SECRET_KEY)


def _get_client():
    global _client
    if _client is not None:
        return _client
    with _lock:
        if _client is not None:
            return _client
        if not enabled():
            return None
        try:
            import boto3
            from botocore.config import Config

            _client = boto3.client(
                "s3",
                endpoint_url=_ENDPOINT,
                aws_access_key_id=_ACCESS_KEY,
                aws_secret_access_key=_SECRET_KEY,
                region_name=_REGION,
                config=Config(
                    signature_version="s3v4",
                    s3={"addressing_style": "path" if _PATH_STYLE else "virtual"},
                ),
            )
            logger.info("Object storage enabled (bucket %s)", _BUCKET)
        except Exception:
            logger.exception("Could not initialise R2; using local disk only")
            _client = None
        return _client


def put(key: str, data: bytes) -> bool:
    client = _get_client()
    if client is None:
        return False
    try:
        client.put_object(Bucket=_BUCKET, Key=key, Body=data)
        return True
    except Exception:
        logger.exception("R2 upload failed for %s", key)
        return False


def list_objects(prefix: str) -> list[dict]:
    """Return [{"key": str, "size": int}, ...] under the prefix."""
    client = _get_client()
    if client is None:
        return []
    found: list[dict] = []
    try:
        paginator = client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=_BUCKET, Prefix=prefix):
            for obj in page.get("Contents", []):
                found.append({"key": obj["Key"], "size": int(obj["Size"])})
    except Exception:
        logger.exception("R2 listing failed for %s", prefix)
    return found


def list_keys(prefix: str) -> list[str]:
    return [item["key"] for item in list_objects(prefix)]


def get(key: str) -> bytes | None:
    client = _get_client()
    if client is None:
        return None
    try:
        return client.get_object(Bucket=_BUCKET, Key=key)["Body"].read()
    except Exception:
        logger.exception("R2 download failed for %s", key)
        return None


def exists(key: str) -> bool:
    client = _get_client()
    if client is None:
        return False
    try:
        client.head_object(Bucket=_BUCKET, Key=key)
        return True
    except Exception:
        return False
