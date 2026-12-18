import json
import mimetypes
import os
import secrets
from datetime import date, datetime
from io import BytesIO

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

from app.controllers.base_controller import BaseController
from app.models.prescription_model import PrescriptionModel
from app.models.user_model import UserModel
from app.models.vault_model import VaultModel
from app.utils.pdf_export import build_encrypted_pdf
from app.utils.vault_files import validate_upload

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


def _as_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


class VaultController(BaseController):
    def __init__(self):
        self.vault_model = VaultModel()
        self.prescription_model = PrescriptionModel()
        self.user_model = UserModel()

    def _is_admin(self, user_row):
        return str((user_row or {}).get("role") or "").strip().lower() == "admin"

    def _record_view(self, row, file_url_builder=None):
        raw_record_date = row.get("record_date")
        has_file = bool(row.get("file_name") or row.get("file_path"))
        if file_url_builder and has_file:
            file_url = file_url_builder(row["id"], False)
            preview_url = file_url_builder(row["id"], True)
        elif has_file:
            file_url = url_for("vault.record_file", record_id=row["id"])
            preview_url = url_for("vault.record_preview", record_id=row["id"])
        else:
            file_url = preview_url = ""
        mime = row.get("file_mime") or mimetypes.guess_type(
            row.get("file_name") or ""
        )[0] or ""
        icon, tone = _record_icon(row.get("record_type"))
        record = dict(row)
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
                "has_file": has_file,
                "file_mime": mime,
                "is_image": mime in ("image/png", "image/jpeg"),
                "status_label": "File attached" if has_file else "Details only",
                "status_class": "attached" if has_file else "empty",
                "file_url": file_url,
                "preview_url": preview_url,
            }
        )
        return record

    def vault(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to open your health vault.",
                "error",
                "auth.login",
            )

        user_id = self.get_current_user_id()
        user_row = self.user_model.find_by_id(user_id) or {}
        is_admin = self._is_admin(user_row)
        user_name = user_row.get("name") or session.get("user_name") or "Patient"
        initials = "".join(part[0] for part in user_name.split()[:2]).upper() or "PT"
        patient_code = (
            self.vault_model.patient_code_for_user(user_id) or f"ML-{user_id:05d}"
        )

        q = request.args.get("q", "").strip()[:100]
        selected_type = request.args.get("type", "").strip()
        show_all = request.args.get("show") == "all"

        if is_admin:
            all_records = self.vault_model.records_for_admin(
                search=q, record_type=selected_type
            ) or []
            total_records = self.vault_model.count_all()
            record_types = self.vault_model.record_types_all() or []
        else:
            all_records = self.vault_model.records_for_user(
                user_id, search=q, record_type=selected_type
            ) or []
            total_records = self.vault_model.count_for_user(user_id)
            record_types = self.vault_model.record_types_for_user(user_id) or []

        matching_count = len(all_records)
        display_rows = all_records if show_all else all_records[:3]

        active_medications = self.prescription_model.active_for_user(user_id) or []
        if active_medications:
            first_medication = active_medications[0]
            medicine = str(first_medication.get("medicine_name", "")).strip().lower()
            dosage = str(first_medication.get("dosage", "")).strip()
            medication_meta = f"Includes {medicine} {dosage}".strip()
        else:
            medication_meta = "No active medications"

        if total_records == 0:
            storage_meta = "Upload your first record"
        else:
            storage_meta = (
                f"{total_records} document{'s' if total_records != 1 else ''} "
                "stored securely"
            )

        if q or selected_type:
            records_label = (
                f"{matching_count} matching record"
                f"{'s' if matching_count != 1 else ''}"
            )
        else:
            records_label = (
                f"{total_records} total record{'s' if total_records != 1 else ''}"
            )

        records = [self._record_view(row) for row in display_rows]
        export_options = [
            {
                "id": row["id"],
                "title": row.get("title") or "",
                "record_type": row.get("record_type") or "",
                "display_date": _format_date(row.get("record_date")),
                "date_iso": (
                    row.get("record_date").isoformat()
                    if hasattr(row.get("record_date"), "isoformat")
                    else str(row.get("record_date") or "")[:10]
                ),
                "owner_name": row.get("owner_name") or "",
            }
            for row in all_records
        ]

        active_links = self.vault_model.active_share_links(user_id) or []
        share_links = []
        for link in active_links:
            share_link = dict(link)
            share_link["expires_label"] = (
                _format_date(link.get("expires_at")) or "No expiry"
            )
            token = link.get("access_token")
            share_link["share_url"] = (
                url_for("vault.shared_vault", token=token, _external=True)
                if token
                else ""
            )
            share_links.append(share_link)

        health_profile = self.vault_model.health_profile_for_user(user_id) or {}
        blood_group = health_profile.get("blood_group") or "Not recorded"
        allergies = health_profile.get("allergies") or user_row.get("allergies") or "None recorded"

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
            records_label=records_label,
            storage_meta=storage_meta,
            active_medications=active_medications,
            medication_meta=medication_meta,
            share_links=share_links,
            record_types=record_types,
            record_type_options=RECORD_TYPE_OPTIONS,
            export_options=export_options,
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
            export_url=url_for("vault.export_records"),
        )

    def _validate_record_fields(self, existing=None):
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

        record_date = (existing or {}).get("record_date") or date.today()
        if raw_date:
            try:
                record_date = date.fromisoformat(raw_date)
            except ValueError:
                errors.append("Enter a valid record date.")
            else:
                if record_date > date.today():
                    errors.append("Record date cannot be in the future.")

        upload_errors, file_info = validate_upload(
            request.files.get("document")
        )
        errors.extend(upload_errors)
        return errors, (title, record_type, facility, record_date, file_info)

    def upload_record(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to upload records.",
                "error",
                "auth.login",
            )

        errors, values = self._validate_record_fields()
        if errors:
            for error in errors:
                flash(error, "error")
            return redirect(url_for("vault.vault"))

        title, record_type, facility, record_date, file_info = values
        file_name = file_data = file_mime = None
        if file_info:
            file_name = file_info["file_name"]
            file_data = file_info["file_data"]
            file_mime = file_info["file_mime"]

        self.vault_model.add_record(
            self.get_current_user_id(),
            title,
            record_type,
            facility,
            record_date,
            ocr_status="stored",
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
        is_admin = self._is_admin(user_row)
        if not is_admin:
            abort(403)

        existing = self.vault_model.record_by_id_for_user(record_id, user_id)
        if not existing and is_admin:
            existing = self.vault_model.record_by_id(record_id)
        if not existing:
            abort(404)
        owner_id = existing.get("user_id", user_id)

        errors, values = self._validate_record_fields(existing)
        if errors:
            for error in errors:
                flash(error, "error")
            return redirect(url_for("vault.vault"))

        title, record_type, facility, record_date, file_info = values
        file_name = file_data = file_mime = None
        if file_info:
            file_name = file_info["file_name"]
            file_data = file_info["file_data"]
            file_mime = file_info["file_mime"]

        self.vault_model.update_record(
            record_id,
            owner_id,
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

    def delete_record(self, record_id):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to delete records.",
                "error",
                "auth.login",
            )

        user_id = self.get_current_user_id()
        user_row = self.user_model.find_by_id(user_id) or {}
        existing = self.vault_model.record_by_id_for_user(record_id, user_id)
        if not existing and self._is_admin(user_row):
            existing = self.vault_model.record_by_id(record_id)
        if not existing:
            abort(404)
        self.vault_model.delete_record(record_id, existing.get("user_id", user_id))
        flash("Record deleted.", "success")
        return redirect(url_for("vault.vault"))

    def export_records(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to export vault records.",
                "error",
                "auth.login",
            )
        if request.method != "POST":
            return redirect(url_for("vault.vault"))

        user_id = self.get_current_user_id()
        user_row = self.user_model.find_by_id(user_id) or {}
        is_admin = self._is_admin(user_row)
        password = request.form.get("password", "")
        errors = []
        if not password.strip():
            errors.append("Enter a password to protect the PDF export.")
        elif len(password) > 128:
            errors.append("Export password must be 128 characters or fewer.")

        date_from = date_to = None
        raw_from = request.form.get("date_from", "").strip()
        raw_to = request.form.get("date_to", "").strip()
        if raw_from:
            try:
                date_from = date.fromisoformat(raw_from)
            except ValueError:
                errors.append("Enter a valid start date.")
        if raw_to:
            try:
                date_to = date.fromisoformat(raw_to)
            except ValueError:
                errors.append("Enter a valid end date.")
        if date_from and date_to and date_from > date_to:
            errors.append("Start date cannot be after end date.")

        selected_ids = set()
        for raw_id in request.form.getlist("record_ids"):
            try:
                selected_ids.add(int(raw_id))
            except (TypeError, ValueError):
                continue
        if request.form.get("bulk_selection") == "1" and not selected_ids:
            errors.append("Select at least one record to export.")

        if errors:
            for error in errors:
                flash(error, "error")
            return redirect(url_for("vault.vault"))

        rows = (
            self.vault_model.records_for_admin()
            if is_admin
            else self.vault_model.records_for_user(user_id)
        ) or []
        filtered = []
        for row in rows:
            if selected_ids and row.get("id") not in selected_ids:
                continue
            record_day = _as_date(row.get("record_date"))
            if date_from and (not record_day or record_day < date_from):
                continue
            if date_to and (not record_day or record_day > date_to):
                continue
            filtered.append(row)

        patient_name = user_row.get("name") or session.get("user_name") or "Patient"
        patient_code = (
            self.vault_model.patient_code_for_user(user_id) or f"ML-{user_id:05d}"
        )
        generated_at = datetime.now().strftime("%d %b %Y %H:%M:%S")
        exported_by = patient_name + (" (admin)" if is_admin else "")
        pdf_rows = [
            (
                row.get("title"),
                row.get("record_type"),
                row.get("facility") or "-",
                _format_date(row.get("record_date")),
                row.get("file_name") or "No file",
            )
            for row in filtered
        ]
        date_from_text = date_from.isoformat() if date_from else ""
        date_to_text = date_to.isoformat() if date_to else ""
        selection_note = (
            f"{len(filtered)} record{'s' if len(filtered) != 1 else ''} selected"
        )
        pdf_bytes = build_encrypted_pdf(
            password,
            patient_name=patient_name,
            patient_identifier=patient_code,
            generated_at=generated_at,
            exported_by=exported_by,
            rows=pdf_rows,
            date_from=date_from_text,
            date_to=date_to_text,
            selection_note=selection_note,
        )
        detail = json.dumps(
            {
                "format": "pdf-encrypted",
                "date_from": date_from_text,
                "date_to": date_to_text,
                "record_ids": sorted(selected_ids),
                "record_count": len(filtered),
                "generated_at": generated_at,
            }
        )
        self.vault_model.log_audit(user_id, "export", detail, len(filtered))

        filename = f"medilink-vault-export-{date.today().isoformat()}.pdf"
        return Response(
            pdf_bytes,
            mimetype="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store",
            },
        )

    def _find_record_for_file(self, record_id):
        user_id = self.get_current_user_id()
        user_row = self.user_model.find_by_id(user_id) or {}
        record = self.vault_model.record_by_id_for_user(record_id, user_id)
        if not record and self._is_admin(user_row):
            record = self.vault_model.record_by_id(record_id)
        return record, user_id

    def _send_record_file(self, stored, owner_id, as_attachment):
        file_name = stored.get("file_name") or "medical-record"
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
                as_attachment=as_attachment,
                download_name=file_name,
                mimetype=file_mime,
            )
        if not stored.get("file_path"):
            abort(404)
        upload_root = os.path.abspath(
            os.path.join(current_app.instance_path, "vault_uploads", str(owner_id))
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
            as_attachment=as_attachment,
            download_name=file_name,
            mimetype=file_mime,
        )

    def record_file(self, record_id):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to open vault files.",
                "error",
                "auth.login",
            )
        record, user_id = self._find_record_for_file(record_id)
        if not record:
            abort(404)
        owner_id = record.get("user_id", user_id)
        stored = self.vault_model.file_for_record(record_id, owner_id)
        if not stored:
            abort(404)
        return self._send_record_file(stored, owner_id, as_attachment=True)

    def record_preview(self, record_id):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to open vault files.",
                "error",
                "auth.login",
            )
        record, user_id = self._find_record_for_file(record_id)
        if not record:
            abort(404)
        owner_id = record.get("user_id", user_id)
        stored = self.vault_model.file_for_record(record_id, owner_id)
        if not stored:
            abort(404)
        response = self._send_record_file(stored, owner_id, as_attachment=False)
        response.headers["Cache-Control"] = "private, no-store"
        return response

    def shared_vault(self, token):
        link = self.vault_model.share_link_by_token(token)
        if not link:
            abort(404)
        expires_at = _as_date(link.get("expires_at"))
        if expires_at and expires_at < date.today():
            return render_template(
                "shared-vault.html",
                link=link,
                owner={},
                records=[],
                expired=True,
                today=date.today().isoformat(),
            ), 410

        owner = self.user_model.find_by_id(link["user_id"]) or {}

        def shared_url(record_id, preview):
            return url_for(
                "vault.shared_record_file",
                token=token,
                record_id=record_id,
                preview="1" if preview else None,
            )

        rows = self.vault_model.records_for_share(link) or []
        records = [self._record_view(row, shared_url) for row in rows]
        return render_template(
            "shared-vault.html",
            link=link,
            owner=owner,
            records=records,
            expired=False,
            today=date.today().isoformat(),
        )

    def shared_record_file(self, token, record_id):
        link = self.vault_model.share_link_by_token(token)
        if not link:
            abort(404)
        expires_at = _as_date(link.get("expires_at"))
        if expires_at and expires_at < date.today():
            abort(404)
        rows = self.vault_model.records_for_share(link) or []
        if not any(str(row.get("id")) == str(record_id) for row in rows):
            abort(404)
        stored = self.vault_model.file_for_record(record_id, link["user_id"])
        if not stored:
            abort(404)
        response = self._send_record_file(
            stored,
            link["user_id"],
            as_attachment=request.args.get("preview") != "1",
        )
        response.headers["Cache-Control"] = "private, no-store"
        return response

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
