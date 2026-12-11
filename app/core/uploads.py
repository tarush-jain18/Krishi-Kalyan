"""
Safe handling of uploaded files.

The client-supplied filename is never used as a path: files are stored under a
random name with an extension chosen from an allow-list, which prevents path
traversal (e.g. ``../../app/main.py``) and overwriting other uploads.
"""

import os
import uuid
from typing import BinaryIO, Iterable

from app.core.exceptions import ValidationException

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
_CHUNK = 1024 * 1024


def safe_extension(filename: str | None, allowed: Iterable[str]) -> str:
    """Return the lower-cased extension of ``filename`` if it is allowed, else raise."""
    ext = os.path.splitext(os.path.basename(filename or ""))[1].lower()
    allowed = set(allowed)
    if ext not in allowed:
        raise ValidationException(
            message="Unsupported file type",
            details={"allowed": sorted(allowed), "received": ext or None},
        )
    return ext


def save_upload(
    source: BinaryIO,
    filename: str | None,
    directory: str,
    allowed_extensions: Iterable[str] = ALLOWED_IMAGE_EXTENSIONS,
    max_bytes: int = MAX_UPLOAD_BYTES,
) -> str:
    """Copy ``source`` into ``directory`` under a random name. Returns the saved path."""
    ext = safe_extension(filename, allowed_extensions)
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, f"{uuid.uuid4().hex}{ext}")

    written = 0
    try:
        with open(path, "wb") as out:
            while chunk := source.read(_CHUNK):
                written += len(chunk)
                if written > max_bytes:
                    raise ValidationException(
                        message="File too large",
                        details={"max_bytes": max_bytes},
                    )
                out.write(chunk)
    except Exception:
        if os.path.exists(path):
            os.remove(path)
        raise

    if written == 0:
        os.remove(path)
        raise ValidationException(message="Uploaded file is empty")

    return path
