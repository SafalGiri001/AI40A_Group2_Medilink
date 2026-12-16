from datetime import date, datetime

from flask import abort, flash, redirect, render_template, request, send_file, session, url_for

from app.controllers.base_controller import BaseController
from app.models.prescription_model import PrescriptionModel
from app.utils import prescription_files
from app.utils.prescription_files import UploadError

MAX_MEDICINES = 20
MAX_NOTES = 2000

FIELD_LIMITS = {
    "doctor_name": ("Doctor's name", 150),
    "hospital_name": ("Hospital or clinic name", 150),
    "medicine_name": ("Medicine name", 150),
    "dosage": ("Dosage", 120),
    "frequency": ("Frequency", 120),
    "duration": ("Duration", 120),
    "instructions": ("Instructions", 255),
}

MEDICINE_FIELDS = (
    "medicine_name",
    "dosage",
    "frequency",
    "duration",
    "instructions",
)

MIME_TYPES = {"pdf": "application/pdf", "jpg": "image/jpeg", "png": "image/png"}


class PrescriptionRecordsController(BaseController):
    """Upload, list, view, edit, delete and download the visitor's own prescriptions."""

    def __init__(self):
        self.prescription_model = PrescriptionModel()

    def dashboard(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to view your prescriptions.", "error", "auth.login"
            )

        user_id = self.get_current_user_id()
        search = request.args.get("q", "").strip()
        date_from = self._parse_date(request.args.get("from", ""))
        date_to = self._parse_date(request.args.get("to", ""))

        return render_template(
            "prescription-records.html",
            prescriptions=self.prescription_model.list_for_user(
                user_id, search, date_from, date_to
            ),
            summary=self.prescription_model.summary_for_user(user_id),
            search=search,
            date_from=date_from.isoformat() if date_from else "",
            date_to=date_to.isoformat() if date_to else "",
            **self._portal_context(),
        )

    def upload(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to upload a prescription.", "error", "auth.login"
            )

        if request.method == "GET":
            return render_template(
                "prescription-upload.html",
                form={},
                medicines=[self._empty_medicine()],
                today=date.today().isoformat(),
                **self._portal_context(),
            )

        form = {
            "doctor_name": request.form.get("doctor_name", "").strip(),
            "hospital_name": request.form.get("hospital_name", "").strip(),
            "prescription_date": request.form.get("prescription_date", "").strip(),
            "notes": request.form.get("notes", "").strip(),
        }
        medicines = self._medicines_from_form()
        prescription_date = self._parse_date(form["prescription_date"])

        errors = self._validate(form, medicines, prescription_date)
        document = request.files.get("document")
        data = extension = None
        if not document or not (document.filename or "").strip():
            errors.append("Please choose a prescription document to upload.")
        else:
            try:
                data, extension = prescription_files.read_document(document)
            except UploadError as error:
                errors.append(str(error))

        if errors:
            return self._reject_upload(form, medicines, errors)

        stored_name = prescription_files.save_document(data, extension)
        try:
            prescription_id = self.prescription_model.create(
                self.get_current_user_id(),
                form["doctor_name"],
                form["hospital_name"],
                prescription_date,
                stored_name,
                form["notes"],
                medicines,
            )
        except Exception:
            prescription_files.delete_document(stored_name)
            raise

        flash("Your prescription has been saved.", "success")
        return redirect(
            url_for("prescription_records.details", prescription_id=prescription_id)
        )

    def details(self, prescription_id):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to view your prescriptions.", "error", "auth.login"
            )

        prescription = self.prescription_model.get_for_user(
            self.get_current_user_id(), prescription_id
        )
        if not prescription:
            abort(404)

        return render_template(
            "prescription-details.html",
            prescription=prescription,
            has_document=bool(prescription_files.document_path(prescription["file_path"])),
            **self._portal_context(),
        )

    def edit(self, prescription_id):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to edit your prescriptions.", "error", "auth.login"
            )

        user_id = self.get_current_user_id()
        prescription = self.prescription_model.get_for_user(user_id, prescription_id)
        if not prescription:
            abort(404)

        if request.method == "GET":
            return self._render_edit(
                prescription,
                self._form_from_prescription(prescription),
                prescription["medicines"] or [self._empty_medicine()],
            )

        form = {
            "doctor_name": request.form.get("doctor_name", "").strip(),
            "hospital_name": request.form.get("hospital_name", "").strip(),
            "prescription_date": request.form.get("prescription_date", "").strip(),
            "notes": request.form.get("notes", "").strip(),
        }
        medicines = self._medicines_from_form()
        prescription_date = self._parse_date(form["prescription_date"])

        errors = self._validate(form, medicines, prescription_date)
        document = request.files.get("document")
        has_new_document = bool(document and (document.filename or "").strip())
        data = extension = None
        if has_new_document:
            try:
                data, extension = prescription_files.read_document(document)
            except UploadError as error:
                errors.append(str(error))

        if errors:
            return self._reject_edit(prescription, form, medicines, errors)

        stored_name = prescription["file_path"]
        if has_new_document:
            stored_name = prescription_files.save_document(data, extension)
        try:
            updated = self.prescription_model.update(
                user_id,
                prescription_id,
                form["doctor_name"],
                form["hospital_name"],
                prescription_date,
                stored_name,
                form["notes"],
                medicines,
            )
        except Exception:
            if has_new_document:
                prescription_files.delete_document(stored_name)
            raise

        if not updated:
            if has_new_document:
                prescription_files.delete_document(stored_name)
            abort(404)

        if has_new_document:
            prescription_files.delete_document(prescription["file_path"])

        flash("Your prescription has been updated.", "success")
        return redirect(
            url_for("prescription_records.details", prescription_id=prescription_id)
        )

    def delete(self, prescription_id):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to delete your prescriptions.", "error", "auth.login"
            )

        stored_name = self.prescription_model.delete(
            self.get_current_user_id(), prescription_id
        )
        if stored_name is False:
            abort(404)

        prescription_files.delete_document(stored_name)
        flash("The prescription has been deleted.", "success")
        return redirect(url_for("prescription_records.dashboard"))

    def document(self, prescription_id):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to download your prescriptions.", "error", "auth.login"
            )

        prescription = self.prescription_model.get_for_user(
            self.get_current_user_id(), prescription_id
        )
        if not prescription:
            abort(404)

        path = prescription_files.document_path(prescription["file_path"])
        if not path:
            abort(404)

        extension = prescription["file_path"].rsplit(".", 1)[-1].lower()
        return send_file(
            path,
            as_attachment=True,
            download_name=(
                f"prescription-{prescription['prescription_date']}-{prescription['id']}"
                f".{extension}"
            ),
            mimetype=MIME_TYPES.get(extension, "application/octet-stream"),
        )

    def _reject_upload(self, form, medicines, errors):
        for error in errors:
            flash(error, "error")
        return render_template(
            "prescription-upload.html",
            form=form,
            medicines=medicines or [self._empty_medicine()],
            today=date.today().isoformat(),
            **self._portal_context(),
        ), 400

    def _render_edit(self, prescription, form, medicines):
        return render_template(
            "prescription-edit.html",
            prescription=prescription,
            form=form,
            medicines=medicines,
            today=date.today().isoformat(),
            has_document=bool(
                prescription_files.document_path(prescription["file_path"])
            ),
            **self._portal_context(),
        )

    def _reject_edit(self, prescription, form, medicines, errors):
        for error in errors:
            flash(error, "error")
        return self._render_edit(
            prescription, form, medicines or [self._empty_medicine()]
        ), 400

    @staticmethod
    def _form_from_prescription(prescription):
        prescription_date = prescription["prescription_date"]
        return {
            "doctor_name": prescription["doctor_name"],
            "hospital_name": prescription["hospital_name"],
            "prescription_date": (
                prescription_date.isoformat()
                if hasattr(prescription_date, "isoformat")
                else str(prescription_date or "")
            ),
            "notes": prescription["notes"] or "",
        }

    def _validate(self, form, medicines, prescription_date):
        errors = []

        for field in ("doctor_name", "hospital_name"):
            label, limit = FIELD_LIMITS[field]
            if not form[field]:
                errors.append(f"{label} is required.")
            elif len(form[field]) > limit:
                errors.append(f"{label} must be {limit} characters or fewer.")

        if not form["prescription_date"]:
            errors.append("Prescription date is required.")
        elif prescription_date is None:
            errors.append("Enter a valid prescription date.")
        elif prescription_date > date.today():
            errors.append("Prescription date cannot be in the future.")

        if len(form["notes"]) > MAX_NOTES:
            errors.append(f"Additional notes must be {MAX_NOTES} characters or fewer.")

        if not medicines:
            errors.append("Add at least one medicine to this prescription.")
        elif len(medicines) > MAX_MEDICINES:
            errors.append(f"A prescription can hold up to {MAX_MEDICINES} medicines.")

        for medicine in medicines:
            for field in MEDICINE_FIELDS:
                label, limit = FIELD_LIMITS[field]
                message = f"{label} must be {limit} characters or fewer."
                if len(medicine[field]) > limit and message not in errors:
                    errors.append(message)

        return errors

    @staticmethod
    def _medicines_from_form():
        """Read the repeated medicine rows, keeping only the ones with a name."""
        values = {name: request.form.getlist(name) for name in MEDICINE_FIELDS}

        medicines = []
        for index in range(len(values["medicine_name"])):
            row = {
                name: values[name][index].strip() if index < len(values[name]) else ""
                for name in MEDICINE_FIELDS
            }
            if row["medicine_name"]:
                medicines.append(row)
        return medicines

    @staticmethod
    def _empty_medicine():
        return {name: "" for name in MEDICINE_FIELDS}

    @staticmethod
    def _parse_date(value):
        """Read a YYYY-MM-DD date, or None when the text is not one."""
        try:
            return datetime.strptime(value.strip(), "%Y-%m-%d").date()
        except (AttributeError, ValueError):
            return None

    @staticmethod
    def _portal_context():
        """The name and initials the shared portal header shows."""
        user_name = session.get("user_name", "")
        initials = "".join(part[0] for part in user_name.split()[:2]).upper()
        return {"user_name": user_name, "initials": initials or "ML"}
