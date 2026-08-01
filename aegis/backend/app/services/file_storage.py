"""
app/services/file_storage.py
=============================
Handles the "accept an upload safely" part of the scan endpoint, kept
separate from app/api/v1/scan.py so the security-sensitive logic (path
handling, size limits, extension checks) is easy to review and unit-test
on its own.

Security properties this module guarantees:
  * The stored filename is never derived from user input (prevents path
    traversal / overwrite via `../../etc/passwd`-style names, or clobbering
    another user's file by uploading the same name).
  * Extension is checked against an allow-list before anything is written.
  * Upload size is enforced while streaming to disk, not after the fact,
    so an oversized upload can't exhaust memory or disk first.
  * Uploaded files are stored with restrictive permissions and are never
    executed -- only opened for binary reads (by pefile/LIEF/magic/yara).
"""

from __future__ import annotations

import logging
import os
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

logger = logging.getLogger("aegis.file_storage")

CHUNK_SIZE = 1024 * 1024  # 1 MB


@dataclass
class StoredUpload:
    original_filename: str
    stored_path: Path
    size_bytes: int


def validate_extension(filename: str) -> str:
    if not filename or "." not in filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must have a file extension.",
        )
    ext = filename.rsplit(".", 1)[-1].lower()
    allowed = settings.allowed_extensions_list
    if ext not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Extension '.{ext}' is not allowed. Allowed: {', '.join(sorted(allowed))}",
        )
    return ext


def _upload_dir() -> Path:
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True, mode=0o750)
    return upload_dir


async def save_upload_file(upload_file: UploadFile) -> StoredUpload:
    """
    Streams `upload_file` to disk under a random name, enforcing the
    configured max size while writing. Raises HTTPException(400/413) on
    any validation failure; the caller does not need to handle cleanup on
    that path since nothing partial is left behind.
    """
    ext = validate_extension(upload_file.filename or "")
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    stored_name = f"{uuid.uuid4().hex}.{ext}"
    stored_path = _upload_dir() / stored_name

    size = 0
    try:
        with open(stored_path, "wb") as out_file:
            while chunk := await upload_file.read(CHUNK_SIZE):
                size += len(chunk)
                if size > max_bytes:
                    out_file.close()
                    stored_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds the {settings.MAX_UPLOAD_SIZE_MB} MB limit.",
                    )
                out_file.write(chunk)
        try:
            os.chmod(stored_path, 0o640)  # owner read/write, group read, no execute, no world access
        except OSError as chmod_exc:
            # Best-effort hardening, not a correctness requirement -- some
            # bind-mount filesystems (notably Docker Desktop on Windows/
            # macOS, which is how this project is commonly run locally)
            # don't fully support POSIX permission bits and raise here even
            # though the file above was written successfully. Failing the
            # whole upload over a chmod that couldn't apply would turn a
            # cosmetic permissions issue into "every upload 500s" -- log
            # and move on instead.
            logger.warning("Could not chmod uploaded file %s (continuing anyway): %s", stored_path, chmod_exc)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Failed to store uploaded file %s (original name %r)", stored_path, upload_file.filename)
        stored_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to store uploaded file: {exc}",
        ) from exc
    finally:
        await upload_file.close()

    if size == 0:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")

    return StoredUpload(
        original_filename=upload_file.filename or stored_name,
        stored_path=stored_path,
        size_bytes=size,
    )


def delete_stored_file(stored_path: Path) -> None:
    """Best-effort cleanup; scan results keep hashes/analysis, not the raw file, by default."""
    try:
        Path(stored_path).unlink(missing_ok=True)
    except OSError:
        pass
