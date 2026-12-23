"""Validation and private storage for uploaded profile pictures."""

import os
import uuid

import config

# Extension the file is saved under, keyed by the extension the visitor supplied.
ALLOWED_EXTENSIONS = {
    "jpg": "jpg",
    "jpeg": "jpg",
    "png": "png",
    "webp": "webp",
}

SIGNATURES = (
    (b"\xff\xd8\xff", "jpg"),
    (b"\x89PNG\r\n\x1a\n", "png"),
)

MIME_TYPES = {
    "jpg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
}


class UploadError(Exception):
    """Raised when an uploaded profile picture cannot be accepted."""


def upload_dir():
    return config.PROFILE_PHOTO_DIR


def read_photo(file_storage):
    """Check an upload and return (image bytes, extension to store it under)."""
    filename = (file_storage.filename or "").strip()
    if not filename:
        raise UploadError("Please choose a profile picture to upload.")

    supplied = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if supplied not in ALLOWED_EXTENSIONS:
        raise UploadError("Only JPG, PNG and WebP images are accepted.")

    limit_mb = config.PROFILE_PHOTO_MAX_UPLOAD_MB
    data = file_storage.stream.read(limit_mb * 1024 * 1024 + 1)
    if not data:
        raise UploadError("The uploaded image is empty.")
    if len(data) > limit_mb * 1024 * 1024:
        raise UploadError(f"The profile picture must be {limit_mb} MB or smaller.")

    detected = next(
        (kind for signature, kind in SIGNATURES if data.startswith(signature)), None
    )
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        detected = "webp"
    if detected is None:
        raise UploadError("That file is not a real JPG, PNG or WebP image.")
    if detected != ALLOWED_EXTENSIONS[supplied]:
        raise UploadError("The file content does not match its extension.")

    return data, detected


def save_photo(data, extension):
    """Write the picture under a random name and return that name."""
    directory = upload_dir()
    os.makedirs(directory, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}.{extension}"
    with open(os.path.join(directory, stored_name), "wb") as handle:
        handle.write(data)
    return stored_name


def photo_path(stored_name):
    """Absolute path of a stored picture, or None when it cannot be served."""
    if not stored_name:
        return None

    root = os.path.realpath(upload_dir())
    path = os.path.realpath(os.path.join(root, os.path.basename(stored_name)))
    if os.path.dirname(path) != root or not os.path.isfile(path):
        return None
    return path


def photo_mimetype(stored_name):
    extension = str(stored_name or "").rsplit(".", 1)[-1].lower()
    return MIME_TYPES.get(extension, "application/octet-stream")


def delete_photo(stored_name):
    """Remove a stored picture, ignoring one that is already gone."""
    path = photo_path(stored_name)
    if path:
        os.remove(path)
