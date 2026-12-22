"""Validation and private storage for uploaded prescription documents."""

import os
import uuid

import config


class UploadError(Exception):
    """Raised when an uploaded document cannot be accepted."""


class PrescriptionFiles:
    """Store and validate private prescription documents on disk."""

    # Extension the file is saved under, keyed by the extension the visitor supplied.
    ALLOWED_EXTENSIONS = {"pdf": "pdf", "jpg": "jpg", "jpeg": "jpg", "png": "png"}

    # Leading bytes every accepted format must start with.
    SIGNATURES = (
        (b"%PDF-", "pdf"),
        (b"\xff\xd8\xff", "jpg"),
        (b"\x89PNG\r\n\x1a\n", "png"),
    )

    @staticmethod
    def upload_dir():
        return config.PRESCRIPTION_UPLOAD_DIR

    @classmethod
    def read_document(cls, file_storage):
        """Check an upload and return (file bytes, extension to store it under)."""
        filename = (file_storage.filename or "").strip()
        if not filename:
            raise UploadError("Please choose a prescription document to upload.")

        supplied = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if supplied not in cls.ALLOWED_EXTENSIONS:
            raise UploadError("Only PDF, JPG, JPEG and PNG documents are accepted.")

        limit_mb = config.PRESCRIPTION_MAX_UPLOAD_MB
        data = file_storage.stream.read(limit_mb * 1024 * 1024 + 1)
        if not data:
            raise UploadError("The uploaded document is empty.")
        if len(data) > limit_mb * 1024 * 1024:
            raise UploadError(f"The document must be {limit_mb} MB or smaller.")

        detected = next(
            (
                kind
                for signature, kind in cls.SIGNATURES
                if data.startswith(signature)
            ),
            None,
        )
        if detected is None:
            raise UploadError("That file is not a real PDF, JPG or PNG document.")
        if detected != cls.ALLOWED_EXTENSIONS[supplied]:
            raise UploadError("The file content does not match its extension.")

        return data, detected

    @classmethod
    def save_document(cls, data, extension):
        """Write the document under a random name and return that name."""
        directory = cls.upload_dir()
        os.makedirs(directory, exist_ok=True)
        stored_name = f"{uuid.uuid4().hex}.{extension}"
        with open(os.path.join(directory, stored_name), "wb") as handle:
            handle.write(data)
        return stored_name

    @classmethod
    def document_path(cls, stored_name):
        """Absolute path of a stored document, or None when it cannot be served."""
        if not stored_name:
            return None

        root = os.path.realpath(cls.upload_dir())
        path = os.path.realpath(os.path.join(root, os.path.basename(stored_name)))
        if os.path.dirname(path) != root or not os.path.isfile(path):
            return None
        return path

    @classmethod
    def delete_document(cls, stored_name):
        """Remove a stored document, ignoring one that is already gone."""
        path = cls.document_path(stored_name)
        if path:
            os.remove(path)


ALLOWED_EXTENSIONS = PrescriptionFiles.ALLOWED_EXTENSIONS
SIGNATURES = PrescriptionFiles.SIGNATURES
upload_dir = PrescriptionFiles.upload_dir
read_document = PrescriptionFiles.read_document
save_document = PrescriptionFiles.save_document
document_path = PrescriptionFiles.document_path
delete_document = PrescriptionFiles.delete_document
