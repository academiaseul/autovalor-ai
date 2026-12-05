"""Minimal object store. Local directory in dev; swap for S3/MinIO (boto3) in production."""
from pathlib import Path

from .config import get_settings


def put(key: str, data: bytes) -> str:
    path = Path(get_settings().object_store_dir) / key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return f"local://{key}"
