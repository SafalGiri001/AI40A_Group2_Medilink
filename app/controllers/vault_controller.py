import csv
import mimetypes
import os
import secrets
from datetime import date, datetime
from io import BytesIO, StringIO

from flask import (
    Response,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.utils import secure_filename

from app.controllers.base_controller import BaseController
from app.models.prescription_model import PrescriptionModel
from app.models.user_model import UserModel
from app.models.vault_model import VaultModel

ALLOWED_UPLOAD_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "webp"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
RECORD_TYPE_OPTIONS = [
    "Laboratory report",
    "Medical report",
    "Diagnostic imaging",
    "Prescription record",
    "Discharge summary",
    "Vaccination record",
]


def _format_date(value):
    if not value:
        return ""
    if hasattr(value, "strftime"):
        return value.strftime("%d %b %Y")
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").strftime("%d %b %Y")
    except ValueError:
        return str(value)


def _csv_cell(value):
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def _record_icon(record_type):
    value = (record_type or "").lower()
    if "lab" in value:
        return "file-text", "blue"
    if "imag" in value or "scan" in value or "x-ray" in value:
        return "scan-line", "purple"
    if "prescription" in value:
        return "clipboard-list", "green"
    if "medical" in value or "checkup" in value:
        return "file-heart", "green"
    return "file-text", "blue"


class VaultController(BaseController):
    def __init__(self):
        self.vault_model = VaultModel()
        self.prescription_model = PrescriptionModel()
        self.user_model = UserModel()

    def vault(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to open your health vault.",
                "error",
                "auth.login",
            )

        user_id = self.get_current_user_id()
        user_row = self.user_model.find_by_id(user_id) or {}
        is_admin = str(user_row.get("role") or "").strip().lower() == "admin"
        user_name = user_row.get("name") or session.get("user_name") or "Patient"
        initials = "".join(part[0] for part in user_name.split()[:2]).upper() or "PT"
        patient_code = (
            self.vault_model.patient_code_for_user(user_id) or f"ML-{user_id:05d}"
        )

        q = request.args.get("q", "").strip()[:100]
        selected_type = request.args.get("type", "").strip()
        show_all = request.args.get("show") == "all"

        all_records = self.vault_model.records_for_user(
            user_id, search=q, record_type=selected_type
        )
        matching_count = len(all_records)
        display_rows = all_records if show_all else all_records[:3]
        total_records = self.vault_model.count_for_user(user_id)
        indexed_count = self.vault_model.indexed_count_for_user(user_id)
        record_types = self.vault_model.record_types_for_user(user_id)

        active_medications = self.prescription_model.active_for_user(user_id) or []
        if active_medications:
            first_medication = active_medications[0]
            medicine = str(first_medication.get("medicine_name", "")).strip().lower()
            dosage = str(first_medication.get("dosage", "")).strip()
            medication_meta = f"Includes {medicine} {dosage}".strip()
        else:
            medication_meta = "No active medications"

        if total_records == 0:
            ocr_meta = "Upload your first record"
        elif indexed_count == total_records:
            ocr_meta = "All files OCR indexed"
        else:
            ocr_meta = f"{indexed_count} of {total_records} OCR indexed"

        if q or selected_type:
            records_label = (
                f"{matching_count} matching record"
                f"{'s' if matching_count != 1 else ''}"
            )
        else:
            records_label = (
                f"{total_records} total record{'s' if total_records != 1 else ''}"
            )

        records = []
        for row in display_rows:
            status = str(row.get("ocr_status") or "indexed").lower()
            if status not in ("indexed", "processing", "failed"):
                status = "indexed"
            icon, tone = _record_icon(row.get("record_type"))
            record = dict(row)
            raw_record_date = row.get("record_date")
            record.update(
                {
                    "display_date": _format_date(raw_record_date),
                    "date_iso": (
                        raw_record_date.isoformat()
                        if hasattr(raw_record_date, "isoformat")
                        else str(raw_record_date or "")[:10]
                    ),
                    "icon": icon,
                    "tone": tone,
                    "ocr_label": status.replace("_", " ").title(),
                    "ocr_class": status,
                    "file_url": (
                        url_for("vault.record_file", record_id=row["id"])
                        if row.get("file_path") or row.get("file_name")
                        else ""
                    ),
                }
            )
            records.append(record)

        active_links = self.vault_model.active_share_links(user_id) or []
        share_links = []
        for link in active_links:
            share_link = dict(link)
            share_link["expires_label"] = (
                _format_date(link.get("expires_at")) or "No expiry"
            )
            share_links.append(share_link)

        health_profile = self.vault_model.health_profile_for_user(user_id) or {}
        blood_group = health_profile.get("blood_group") or "Not recorded"
        allergies = health_profile.get("allergies") or "None recorded"

        def vault_url(**extra):
            params = {}
            if q:
                params["q"] = q
            if selected_type:
                params["type"] = selected_type
            params.update(extra)
            return url_for("vault.vault", **params)

        return render_template(
            "vault.html",
            user_name=user_name,
            initials=initials,
            patient_code=patient_code,
            records=records,
            total_records=total_records,
            matching_count=matching_count,
            indexed_count=indexed_count,
            records_label=records_label,
            ocr_meta=ocr_meta,
            active_medications=active_medications,
            medication_meta=medication_meta,
            share_links=share_links,
            record_types=record_types,
            record_type_options=RECORD_TYPE_OPTIONS,
            q=q,
            selected_type=selected_type,
            show_all=show_all,
            blood_group=blood_group,
            allergies=allergies,
            is_admin=is_admin,
            today=date.today().isoformat(),
            view_all_url=vault_url(show="all"),
            recent_url=vault_url(),
            clear_url=url_for("vault.vault"),
            export_url=url_for(
                "vault.export_records",
                **{k: v for k, v in (("q", q), ("type", selected_type)) if v},
            ),
        )

    def upload_record(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to upload records.",
                "error",
                "auth.login",
            )

        user_id = self.get_current_user_id()
        title = request.form.get("title", "").strip()
        record_type = request.form.get("record_type", "").strip()
        facility = request.form.get("facility", "").strip()
        raw_date = request.form.get("record_date", "").strip()

        errors = []
        if not title:
            errors.append("Record title is required.")
        elif len(title) > 160:
            errors.append("Record title must be 160 characters or fewer.")
        if not record_type:
            errors.append("Choose a record type.")
        elif len(record_type) > 80:
            errors.append("Record type must be 80 characters or fewer.")
        if len(facility) > 160:
            errors.append("Hospital or clinic name must be 160 characters or fewer.")

        record_date = date.today()
        if raw_date:
            try:
                record_date = date.fromisoformat(raw_date)
            except ValueError:
                errors.append("Enter a valid record date.")
            else:
                if record_date > date.today():
                    errors.append("Record date cannot be in the future.")

        upload = request.files.get("document")
        filename = ""
        if upload and upload.filename:
            filename = secure_filename(upload.filename)
            extension = (
                filename.rsplit(".", 1)[1].lower() if "." in filename else ""
            )
            if not filename or extension not in ALLOWED_UPLOAD_EXTENSIONS:
                errors.append("Upload a PDF or image file (PNG, JPG, JPEG, WEBP).")
            else:
                upload.stream.seek(0, os.SEEK_END)
                size = upload.stream.tell()
                upload.stream.seek(0)
                if size > MAX_UPLOAD_BYTES:
                    errors.append("The uploaded file must be 10 MB or smaller.")

        if errors:
            for error in errors:
                flash(error, "error")
            return redirect(url_for("vault.vault"))

        file_name = None
        file_data = None
        file_mime = None
        if filename:
            upload.stream.seek(0)
            file_data = upload.stream.read(MAX_UPLOAD_BYTES + 1)
            if len(file_data) > MAX_UPLOAD_BYTES:
                flash("The uploaded file must be 10 MB or smaller.", "error")
                return redirect(url_for("vault.vault"))
            uploaded_mime = (upload.mimetype or "").strip()
            guessed_mime = mimetypes.guess_type(filename)[0]
            if not uploaded_mime or uploaded_mime == "application/octet-stream":
                file_mime = guessed_mime or "application/octet-stream"
            else:
                file_mime = uploaded_mime
            file_name = filename

        self.vault_model.add_record(
            user_id,
            title,
            record_type,
            facility,
            record_date,
            ocr_status="indexed",
            file_name=file_name,
            file_path=None,
            file_data=file_data,
            file_mime=file_mime,
        )
        flash("Record uploaded to your vault.", "success")
        return redirect(url_for("vault.vault"))

    def update_record(self, record_id):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to update records.",
                "error",
                "auth.login",
            )

        user_id = self.get_current_user_id()
        user_row = self.user_model.find_by_id(user_id) or {}
        if str(user_row.get("role") or "").strip().lower() != "admin":
            abort(403)

        existing = self.vault_model.record_by_id_for_user(record_id, user_id)
        if not existing:
            abort(404)

        title = request.form.get("title", "").strip()
        record_type = request.form.get("record_type", "").strip()
        facility = request.form.get("facility", "").strip()
        raw_date = request.form.get("record_date", "").strip()

        errors = []
        if not title:
            errors.append("Record title is required.")
        elif len(title) > 160:
            errors.append("Record title must be 160 characters or fewer.")
        if not record_type:
            errors.append("Choose a record type.")
        elif len(record_type) > 80:
            errors.append("Record type must be 80 characters or fewer.")
        if len(facility) > 160:
            errors.append("Hospital or clinic name must be 160 characters or fewer.")

        record_date = existing.get("record_date") or date.today()
        if raw_date:
            try:
                record_date = date.fromisoformat(raw_date)
            except ValueError:
                errors.append("Enter a valid record date.")
            else:
                if record_date > date.today():
                    errors.append("Record date cannot be in the future.")

        upload = request.files.get("document")
        filename = ""
        if upload and upload.filename:
            filename = secure_filename(upload.filename)
            extension = (
                filename.rsplit(".", 1)[1].lower() if "." in filename else ""
            )
            if not filename or extension not in ALLOWED_UPLOAD_EXTENSIONS:
                errors.append("Upload a PDF or image file (PNG, JPG, JPEG, WEBP).")
            else:
                upload.stream.seek(0, os.SEEK_END)
                size = upload.stream.tell()
                upload.stream.seek(0)
                if size > MAX_UPLOAD_BYTES:
                    errors.append("The uploaded file must be 10 MB or smaller.")

        if errors:
            for error in errors:
                flash(error, "error")
            return redirect(url_for("vault.vault"))

        file_name = None
        file_data = None
        file_mime = None
        if filename:
            upload.stream.seek(0)
            file_data = upload.stream.read(MAX_UPLOAD_BYTES + 1)
            if len(file_data) > MAX_UPLOAD_BYTES:
                flash("The uploaded file must be 10 MB or smaller.", "error")
                return redirect(url_for("vault.vault"))
            uploaded_mime = (upload.mimetype or "").strip()
            guessed_mime = mimetypes.guess_type(filename)[0]
            if not uploaded_mime or uploaded_mime == "application/octet-stream":
                file_mime = guessed_mime or "application/octet-stream"
            else:
                file_mime = uploaded_mime
            file_name = filename

        self.vault_model.update_record(
            record_id,
            user_id,
            title,
            record_type,
            facility,
            record_date,
            file_name=file_name,
            file_data=file_data,
            file_mime=file_mime,
        )
        flash("Record updated.", "success")
        return redirect(url_for("vault.vault"))

    def export_records(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to export vault records.",
                "error",
                "auth.login",
            )

        q = request.args.get("q", "").strip()[:100]
        selected_type = request.args.get("type", "").strip()
        rows = self.vault_model.records_for_user(
            self.get_current_user_id(), search=q, record_type=selected_type
        )

        buffer = StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "Record title",
                "Record type",
                "Facility",
                "Record date",
                "File name",
                "OCR status",
                "Uploaded on",
            ]
        )
        for row in rows:
            writer.writerow(
                [
                    _csv_cell(row.get("title")),
                    _csv_cell(row.get("record_type")),
                    _csv_cell(row.get("facility")),
                    _csv_cell(_format_date(row.get("record_date"))),
                    _csv_cell(row.get("file_name")),
                    _csv_cell(
                        str(row.get("ocr_status") or "indexed").replace("_", " ").title()
                    ),
                    _csv_cell(_format_date(row.get("created_at"))),
                ]
            )

        filename = f"medilink-vault-records-{date.today().isoformat()}.csv"
        return Response(
            "\ufeff" + buffer.getvalue(),
            mimetype="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"'
            },
        )

    def record_file(self, record_id):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to open vault files.",
                "error",
                "auth.login",
            )

        user_id = self.get_current_user_id()
        record = self.vault_model.record_by_id_for_user(record_id, user_id)
        if not record:
            abort(404)

        stored = self.vault_model.file_for_record(record_id, user_id)
        if not stored:
            abort(404)

        file_name = (
            stored.get("file_name") or record.get("file_name") or "medical-record"
        )
        file_mime = (
            stored.get("file_mime")
            or mimetypes.guess_type(file_name)[0]
            or "application/octet-stream"
        )

        if stored.get("file_data") is not None:
            data = stored["file_data"]
            if isinstance(data, (bytearray, memoryview)):
                data = bytes(data)
            return send_file(
                BytesIO(data),
                as_attachment=True,
                download_name=file_name,
                mimetype=file_mime,
            )

        if not stored.get("file_path"):
            abort(404)

        upload_root = os.path.abspath(
            os.path.join(current_app.instance_path, "vault_uploads", str(user_id))
        )
        file_path = os.path.abspath(
            os.path.join(current_app.instance_path, stored["file_path"])
        )
        if not file_path.startswith(upload_root + os.sep) or not os.path.isfile(
            file_path
        ):
            abort(404)

        return send_file(
            file_path,
            as_attachment=True,
            download_name=file_name,
            mimetype=file_mime,
        )

    def create_share_link(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to manage share links.",
                "error",
                "auth.login",
            )

        user_id = self.get_current_user_id()
        recipient = request.form.get("recipient", "").strip()
        scope = request.form.get("scope", "").strip() or "All vault records"
        raw_expiry = request.form.get("expires_at", "").strip()

        errors = []
        if not recipient:
            errors.append("Recipient name is required.")
        elif len(recipient) > 160:
            errors.append("Recipient name must be 160 characters or fewer.")
        if len(scope) > 160:
            errors.append("Scope must be 160 characters or fewer.")

        expires_at = None
        if raw_expiry:
            try:
                expires_at = date.fromisoformat(raw_expiry)
            except ValueError:
                errors.append("Enter a valid expiry date.")
            else:
                if expires_at < date.today():
                    errors.append("Expiry date cannot be in the past.")

        if errors:
            for error in errors:
                flash(error, "error")
            return redirect(url_for("vault.vault"))

        token = secrets.token_urlsafe(18)
        self.vault_model.add_share_link(
            user_id, recipient, scope, token, expires_at
        )
        flash("Share link created.", "success")
        return redirect(url_for("vault.vault"))

    def revoke_share_link(self, link_id):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to manage share links.",
                "error",
                "auth.login",
            )

        if self.vault_model.revoke_share_link(
            link_id, self.get_current_user_id()
        ):
            flash("Share link revoked.", "success")
        else:
            flash("Share link not found.", "error")
        return redirect(url_for("vault.vault"))
