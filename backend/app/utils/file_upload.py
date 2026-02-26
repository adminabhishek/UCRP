"""
app/utils/file_upload.py
-------------------------
Media upload handler for complaint attachments. (Phase 4)

Validates MIME type + size, saves to dated subdirectory with UUID filename.
"""

import os
import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import FileTooLargeException, InvalidFileTypeException

ALLOWED_IMAGE_MIME_TYPES: dict[str, str] = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}

ALLOWED_VIDEO_MIME_TYPES: dict[str, str] = {
    "video/mp4": "mp4",
    "video/webm": "webm",
    "video/quicktime": "mov",
}


def _get_upload_dir() -> str:
    base = os.path.join(os.getcwd(), settings.UPLOAD_DIR)
    os.makedirs(base, exist_ok=True)
    return base


def _dated_subdir() -> str:
    now = datetime.now(timezone.utc)
    subdir = os.path.join(_get_upload_dir(), str(now.year), f"{now.month:02d}")
    os.makedirs(subdir, exist_ok=True)
    return subdir


def validate_image(file: UploadFile) -> str:
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_IMAGE_MIME_TYPES:
        raise InvalidFileTypeException(allowed=list(ALLOWED_IMAGE_MIME_TYPES.keys()))
    return ALLOWED_IMAGE_MIME_TYPES[content_type]


def validate_video(file: UploadFile) -> str:
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_VIDEO_MIME_TYPES:
        raise InvalidFileTypeException(allowed=list(ALLOWED_VIDEO_MIME_TYPES.keys()))
    return ALLOWED_VIDEO_MIME_TYPES[content_type]


async def save_upload_file(file: UploadFile, kind: str = "image") -> str:
    """
    Validate and persist a single uploaded media file to local disk.
    Returns the relative path stored in the complaint document.
    """
    if kind == "video":
        extension = validate_video(file)
    else:
        extension = validate_image(file)
    content = await file.read()

    if len(content) > settings.max_upload_bytes:
        raise FileTooLargeException(max_mb=settings.MAX_UPLOAD_SIZE_MB)

    filename = f"{uuid.uuid4().hex}.{extension}"
    subdir = _dated_subdir()
    full_path = os.path.join(subdir, filename)

    with open(full_path, "wb") as f:
        f.write(content)

    return os.path.relpath(full_path, os.getcwd())


async def save_multiple_uploads(
    files: List[UploadFile],
    max_files: int = 3,
    kind: str = "image",
) -> List[str]:
    """Process and save multiple uploaded media files."""
    if not files:
        return []

    files = files[:max_files]
    saved_paths: List[str] = []
    for file in files:
        path = await save_upload_file(file, kind=kind)
        saved_paths.append(path)
    return saved_paths
