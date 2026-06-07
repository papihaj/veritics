"""Local file storage — replaces S3 for self-hosted / demo deployments."""

from pathlib import Path
from typing import Any

from app.core.config import UPLOAD_DIR


def upload_file(s3_key: str, file_content: bytes) -> None:
    """Save file bytes to local storage under UPLOAD_DIR/{s3_key}."""
    dest = UPLOAD_DIR / s3_key
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(file_content)


def delete_file(s3_key: str) -> None:
    """Delete a locally-stored file."""
    path = UPLOAD_DIR / s3_key
    if path.exists():
        path.unlink()


def get_object_stream(s3_key: str) -> tuple[Any, str | None, int | None]:
    """
    Read a locally-stored file and return (content_bytes, content_type, content_length).
    Mirrors the S3 get_object_stream interface used by streaming endpoints.
    """
    from io import BytesIO

    path = UPLOAD_DIR / s3_key
    if not path.exists():
        raise FileNotFoundError(f"File not found: {s3_key}")
    data = path.read_bytes()
    return BytesIO(data), "application/octet-stream", len(data)
