import os

from werkzeug.utils import secure_filename

ALLOWED_UPLOAD_EXTENSIONS = {
    "pdf": "application/pdf",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
UPLOAD_TYPE_MESSAGE = "Upload a PDF or image file (PNG, JPG, JPEG)."

_EICAR = (
    b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
)
_MALWARE_SIGNATURES = (
    b"<?php",
    b"<script",
    b"/javascript",
    b"/embeddedfile",
    b"/launch",
    b"/openaction",
)


def detect_mime(data):
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return None


def _looks_like_executable(data):
    head = data[:4]
    return (
        head.startswith(b"MZ")
        or head == b"\x7fELF"
        or head in (b"\xca\xfe\xba\xbe", b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf")
    )


def scan_upload(data):
    """Return (clean, reason). Rejects known malware markers and active content."""
    if not data:
        return False, "empty file"
    if _EICAR in data:
        return False, "EICAR test signature"
    if _looks_like_executable(data):
        return False, "executable header"
    lowered = data.lower()
    for signature in _MALWARE_SIGNATURES:
        if signature in lowered:
            return False, "suspicious active content"
    return True, ""


def validate_upload(upload):
    """Validate and scan an uploaded document before it touches storage."""
    if not upload or not upload.filename:
        return [], None

    errors = []
    filename = secure_filename(upload.filename)
    if not filename or "." not in filename:
        return [UPLOAD_TYPE_MESSAGE], None
    extension = filename.rsplit(".", 1)[1].lower()
    if extension not in ALLOWED_UPLOAD_EXTENSIONS:
        return [UPLOAD_TYPE_MESSAGE], None

    upload.stream.seek(0, os.SEEK_END)
    size = upload.stream.tell()
    upload.stream.seek(0)
    if size > MAX_UPLOAD_BYTES:
        return ["The uploaded file must be 10 MB or smaller."], None

    data = upload.stream.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        return ["The uploaded file must be 10 MB or smaller."], None
    if not data:
        return ["The uploaded file is empty."], None

    detected_mime = detect_mime(data)
    if not detected_mime:
        return ["The file content is not a valid PDF, PNG or JPEG file."], None
    expected_mime = ALLOWED_UPLOAD_EXTENSIONS[extension]
    if detected_mime != expected_mime:
        return ["The file content does not match its extension."], None

    declared_mime = (upload.mimetype or "").strip().lower()
    if declared_mime and declared_mime not in ("application/octet-stream", "image/jpg"):
        if declared_mime != detected_mime:
            return ["The file type does not match its content."], None

    clean, _reason = scan_upload(data)
    if not clean:
        return [
            "The uploaded file failed the malware scan and was not stored."
        ], None

    return errors, {
        "file_name": filename,
        "file_data": data,
        "file_mime": detected_mime,
    }
