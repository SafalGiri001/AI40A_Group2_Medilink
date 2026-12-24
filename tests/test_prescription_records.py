import io
import os
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.routes.prescription_records_routes import PrescriptionRecordsRoutes
from app.utils import prescription_files


ROOT = Path(__file__).resolve().parents[1]

PDF_BYTES = b"%PDF-1.4\n%prescription document\n"
JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF" + b"\x00" * 32
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_prescription_records_app():
    app = Flask(
        "medilink-prescription-records-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["RATELIMIT_ENABLED"] = False
    csrf.init_app(app)
    limiter.init_app(app)

    @app.context_processor
    def inject_current_year():
        return {"current_year": 2026}

    app.register_blueprint(
        _stub_blueprint(
            "pages",
            [
                ("/", "home", "home"),
                ("/about", "about", "about"),
                ("/contact", "contact", "contact"),
                ("/privacy-policy", "privacy", "privacy"),
                ("/terms-of-use", "terms", "terms"),
                ("/first-aid", "first_aid", "first_aid"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "auth",
            [
                ("/login", "login", "login"),
                ("/signup", "signup", "signup"),
                ("/logout", "logout", "logout"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint("dashboard", [("/dashboard", "dashboard", "dashboard")])
    )
    app.register_blueprint(
        _stub_blueprint("doctors", [("/doctors", "search", "doctors")])
    )
    app.register_blueprint(
        _stub_blueprint("calendar", [("/calendar", "index", "calendar")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "map",
            [
                ("/map", "facility_map", "map"),
                ("/hospitalsearch", "hospital_search", "hospitalsearch"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "prescriptions",
            [("/prescription-checker", "checker", "prescription-checker")],
        )
    )
    app.register_blueprint(
        _stub_blueprint("vault", [("/vault", "vault", "vault")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "emergency",
            [
                ("/emergency-contact", "emergency_contact", "emergency-contact"),
                ("/emergency-support", "emergency_support", "emergency-support"),
                ("/emergencyfinder", "emergency_finder", "emergency-finder"),
                ("/emergency-qr", "emergency_qr", "emergency-qr"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint("profile", [("/profile", "profile", "profile")])
    )
    app.register_blueprint(
        _stub_blueprint("feedback", [("/feedback", "index", "feedback")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "hospital",
            [
                ("/hospitalprofile", "profile", "hospitalprofile"),
                (
                    "/hospitalprofile/<int:hospital_id>",
                    "profile_by_id",
                    "hospitalprofile",
                ),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "health_history",
            [("/health-history", "index", "health-history")],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "medicine_reminder",
            [("/medicine-reminder", "index", "medicine-reminder")],
        )
    )

    routes = PrescriptionRecordsRoutes()
    routes.register()
    app.register_blueprint(routes.bp)

    return app, routes.controller


class FakePrescriptionModel:
    """Stands in for the database so the routes can be tested on their own."""

    def __init__(self):
        self.rows = []
        self.list_calls = []

    def add(self, user_id, doctor_name, hospital_name, prescription_date,
            medicines, file_path="stored.pdf", notes=""):
        row = {
            "id": len(self.rows) + 1,
            "user_id": user_id,
            "doctor_name": doctor_name,
            "hospital_name": hospital_name,
            "prescription_date": prescription_date,
            "file_path": file_path,
            "notes": notes,
            "status": "active",
            "medicines": medicines,
            "medicine_count": len(medicines),
        }
        self.rows.append(row)
        return row

    def list_for_user(self, user_id, search="", date_from=None, date_to=None):
        self.list_calls.append((user_id, search, date_from, date_to))
        rows = [row for row in self.rows if row["user_id"] == user_id]

        if search:
            needle = search.lower()
            rows = [
                row
                for row in rows
                if needle in row["doctor_name"].lower()
                or needle in row["hospital_name"].lower()
                or any(
                    needle in item["medicine_name"].lower()
                    for item in row["medicines"]
                )
            ]

        if date_from:
            rows = [row for row in rows if row["prescription_date"] >= date_from]
        if date_to:
            rows = [row for row in rows if row["prescription_date"] <= date_to]

        return rows

    def get_for_user(self, user_id, prescription_id):
        for row in self.rows:
            if row["id"] == prescription_id and row["user_id"] == user_id:
                return {
                    **row,
                    "medicines": [dict(medicine) for medicine in row["medicines"]],
                }
        return None

    def summary_for_user(self, user_id):
        rows = [row for row in self.rows if row["user_id"] == user_id]
        return {
            "total_prescriptions": len(rows),
            "total_medicines": sum(len(row["medicines"]) for row in rows),
            "latest_date": max(
                (row["prescription_date"] for row in rows), default=None
            ),
        }

    def create(self, user_id, doctor_name, hospital_name, prescription_date,
               file_path, notes, medicines):
        row = self.add(
            user_id,
            doctor_name,
            hospital_name,
            prescription_date,
            medicines,
            file_path=file_path,
            notes=notes,
        )
        return row["id"]

    def update(self, user_id, prescription_id, doctor_name, hospital_name,
               prescription_date, file_path, notes, medicines):
        for row in self.rows:
            if row["id"] == prescription_id and row["user_id"] == user_id:
                row.update(
                    doctor_name=doctor_name,
                    hospital_name=hospital_name,
                    prescription_date=prescription_date,
                    file_path=file_path,
                    notes=notes,
                    medicines=medicines,
                    medicine_count=len(medicines),
                )
                return True
        return False

    def delete(self, user_id, prescription_id):
        for index, row in enumerate(self.rows):
            if row["id"] == prescription_id and row["user_id"] == user_id:
                self.rows.pop(index)
                return row["file_path"] or ""
        return False


def medicine(name, dosage="", frequency="", duration="", instructions=""):
    return {
        "medicine_name": name,
        "dosage": dosage,
        "frequency": frequency,
        "duration": duration,
        "instructions": instructions,
    }


class PrescriptionRecordRouteTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_prescription_records_app()
        self.model = FakePrescriptionModel()
        self.controller.prescription_model = self.model
        self.client = self.app.test_client()
        self.upload_dir = tempfile.mkdtemp(prefix="rx-test-")
        self.addCleanup(shutil.rmtree, self.upload_dir, True)
        patcher = patch(
            "config.PRESCRIPTION_UPLOAD_DIR", self.upload_dir
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def sign_in(self, user_id=1, user_name="Asha Rai"):
        with self.client.session_transaction() as session:
            session["user_id"] = user_id
            session["user_name"] = user_name

    def upload(self, **overrides):
        data = {
            "doctor_name": "Dr. Anjali Rao",
            "hospital_name": "City Hospital",
            "prescription_date": "2026-12-01",
            "notes": "Take after food",
            "medicine_name": ["Aspirin", "Warfarin"],
            "dosage": ["75 mg", "5 mg"],
            "frequency": ["Once daily", "Once daily"],
            "duration": ["30 days", "30 days"],
            "instructions": ["After food", ""],
            "document": (io.BytesIO(PDF_BYTES), "scan.pdf"),
        }
        data.update(overrides)
        return self.client.post(
            "/prescriptions/upload", data=data, content_type="multipart/form-data"
        )

    def edit(self, prescription_id=1, document=None, **overrides):
        data = {
            "doctor_name": "Dr. Anjali Rao",
            "hospital_name": "City Hospital",
            "prescription_date": "2026-12-01",
            "notes": "Take after food",
            "medicine_name": ["Aspirin", "Warfarin"],
            "dosage": ["75 mg", "5 mg"],
            "frequency": ["Once daily", "Once daily"],
            "duration": ["30 days", "30 days"],
            "instructions": ["After food", ""],
        }
        if document is not None:
            data["document"] = document
        data.update(overrides)
        return self.client.post(
            f"/prescriptions/{prescription_id}/edit",
            data=data,
            content_type="multipart/form-data",
        )

    # Access control

    def test_every_prescription_page_needs_a_signed_in_user(self):
        for path in (
            "/prescriptions",
            "/prescriptions/upload",
            "/prescriptions/1",
            "/prescriptions/1/edit",
            "/prescriptions/1/document",
        ):
            with self.subTest(path=path):
                response = self.client.get(path)

                self.assertEqual(response.status_code, 302)
                self.assertIn("/login", response.headers["Location"])

    def test_delete_requires_a_signed_in_user(self):
        response = self.client.post("/prescriptions/1/delete")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_signed_in_user_sees_the_prescriptions_page(self):
        self.sign_in()

        response = self.client.get("/prescriptions")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("My Prescriptions", html)
        self.assertIn(
            "Manage and access your medical prescriptions securely.", html
        )
        self.assertIn("Upload Prescription", html)
        self.assertIn("Prescription Records", html)

    # Dashboard content

    def test_dashboard_shows_totals_and_history(self):
        self.sign_in()
        self.model.add(
            1,
            "Dr. Anjali Rao",
            "City Hospital",
            date(2026, 12, 1),
            [medicine("Aspirin"), medicine("Warfarin")],
        )
        self.model.add(
            1,
            "Dr. Bikram Shah",
            "Metro Clinic",
            date(2026, 11, 15),
            [medicine("Ibuprofen")],
        )

        html = self.client.get("/prescriptions").get_data(as_text=True)

        self.assertIn("Total Prescriptions", html)
        self.assertIn("Total Medicines", html)
        self.assertIn("Most Recent Prescription", html)
        self.assertIn("2026-12-01", html)
        self.assertIn("2 medicines", html)
        self.assertIn("1 medicine", html)
        self.assertIn("View Details", html)
        self.assertIn("Download", html)
        self.assertLess(
            html.index("Dr. Anjali Rao"), html.index("Dr. Bikram Shah")
        )

    def test_dashboard_shows_an_empty_state_without_records(self):
        self.sign_in()

        html = self.client.get("/prescriptions").get_data(as_text=True)

        self.assertIn("You have not uploaded any prescriptions yet.", html)

    def test_dashboard_passes_search_and_date_filters_to_the_model(self):
        self.sign_in()

        self.client.get("/prescriptions?q=aspirin&from=2026-11-01&to=2026-12-01")

        self.assertEqual(
            self.model.list_calls[-1],
            (1, "aspirin", date(2026, 11, 1), date(2026, 12, 1)),
        )

    def test_dashboard_ignores_a_date_it_cannot_read(self):
        self.sign_in()

        response = self.client.get("/prescriptions?from=not-a-date&to=")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.model.list_calls[-1], (1, "", None, None))

    def test_dashboard_reports_when_filters_match_nothing(self):
        self.sign_in()
        self.model.add(
            1, "Dr. Anjali Rao", "City Hospital", date(2026, 12, 1), [medicine("Aspirin")]
        )

        html = self.client.get("/prescriptions?q=paracetamol").get_data(as_text=True)

        self.assertIn("No prescriptions match your search or date range.", html)

    # Upload

    def test_upload_stores_the_prescription_and_its_medicines(self):
        self.sign_in()

        response = self.upload()

        self.assertEqual(response.status_code, 302)
        self.assertIn("/prescriptions/1", response.headers["Location"])

        saved = self.model.rows[0]
        self.assertEqual(saved["doctor_name"], "Dr. Anjali Rao")
        self.assertEqual(saved["hospital_name"], "City Hospital")
        self.assertEqual(saved["prescription_date"], date(2026, 12, 1))
        self.assertEqual(saved["notes"], "Take after food")
        self.assertEqual(
            [row["medicine_name"] for row in saved["medicines"]],
            ["Aspirin", "Warfarin"],
        )
        self.assertEqual(saved["medicines"][0]["dosage"], "75 mg")
        self.assertEqual(saved["medicines"][1]["instructions"], "")

    def test_upload_stores_the_document_under_a_random_name(self):
        self.sign_in()

        self.upload()

        stored = self.model.rows[0]["file_path"]
        self.assertTrue(stored.endswith(".pdf"))
        self.assertNotIn("scan", stored)
        self.assertEqual(len(os.listdir(self.upload_dir)), 1)

    def test_upload_rejects_a_file_type_that_is_not_allowed(self):
        self.sign_in()

        response = self.upload(document=(io.BytesIO(b"just text"), "notes.txt"))

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.model.rows, [])
        self.assertEqual(os.listdir(self.upload_dir), [])

    def test_upload_rejects_a_file_whose_content_does_not_match_its_extension(self):
        self.sign_in()

        response = self.upload(document=(io.BytesIO(JPEG_BYTES), "fake.pdf"))

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.model.rows, [])

    def test_upload_rejects_an_empty_file(self):
        self.sign_in()

        response = self.upload(document=(io.BytesIO(b""), "empty.pdf"))

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.model.rows, [])

    def test_upload_rejects_a_missing_document(self):
        self.sign_in()

        response = self.upload(document=(io.BytesIO(b""), ""))

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.model.rows, [])

    def test_upload_needs_at_least_one_medicine(self):
        self.sign_in()

        response = self.upload(medicine_name=["", ""], dosage=["", ""])

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.model.rows, [])

    def test_upload_rejects_a_date_in_the_future(self):
        self.sign_in()

        response = self.upload(prescription_date="2099-01-01")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.model.rows, [])

    def test_upload_rejects_a_date_it_cannot_read(self):
        self.sign_in()

        response = self.upload(prescription_date="01-12-2026")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.model.rows, [])

    def test_upload_rejects_a_doctor_name_that_is_too_long(self):
        self.sign_in()

        response = self.upload(doctor_name="D" * 151)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.model.rows, [])

    def test_upload_accepts_an_image_document(self):
        self.sign_in()

        response = self.upload(document=(io.BytesIO(PNG_BYTES), "photo.png"))

        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.model.rows[0]["file_path"].endswith(".png"))

    def test_upload_keeps_the_entered_values_when_it_rejects_the_form(self):
        self.sign_in()

        response = self.upload(doctor_name="")

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 400)
        self.assertIn("City Hospital", html)
        self.assertIn("Aspirin", html)

    def test_upload_without_a_csrf_token_is_rejected(self):
        self.sign_in()
        self.app.config["WTF_CSRF_ENABLED"] = True

        response = self.upload()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.model.rows, [])

    def test_upload_page_includes_automatic_interaction_check(self):
        self.sign_in()

        response = self.client.get("/prescriptions/upload")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('id="prescriptionUploadForm"', html)
        self.assertIn('id="uploadConflictResults"', html)
        self.assertIn("Interaction check", html)
        self.assertIn("recorded allergies", html)
        self.assertIn("prescription-records.js", html)

    # Details and download

    def test_details_shows_the_prescription_and_its_medicines(self):
        self.sign_in()
        self.model.add(
            1,
            "Dr. Anjali Rao",
            "City Hospital",
            date(2026, 12, 1),
            [
                medicine("Aspirin", "75 mg", "Once daily", "30 days", "After food"),
                medicine("Warfarin", "5 mg", "Once daily", "30 days"),
            ],
            notes="Take after food",
        )

        html = self.client.get("/prescriptions/1").get_data(as_text=True)

        self.assertIn("Dr. Anjali Rao", html)
        self.assertIn("City Hospital", html)
        self.assertIn("2026-12-01", html)
        self.assertIn("Take after food", html)
        self.assertIn("Aspirin", html)
        self.assertIn("75 mg", html)
        self.assertIn("Once daily", html)
        self.assertIn("30 days", html)
        self.assertIn("After food", html)
        self.assertIn("Back to My Prescriptions", html)

    def test_details_of_another_users_prescription_is_not_found(self):
        self.sign_in(user_id=2)
        self.model.add(
            1, "Dr. Anjali Rao", "City Hospital", date(2026, 12, 1), [medicine("Aspirin")]
        )

        response = self.client.get("/prescriptions/1")

        self.assertEqual(response.status_code, 404)

    def test_document_download_only_works_for_the_owner(self):
        self.sign_in()
        self.model.add(
            1,
            "Dr. Anjali Rao",
            "City Hospital",
            date(2026, 12, 1),
            [medicine("Aspirin")],
        )
        with open(os.path.join(self.upload_dir, "stored.pdf"), "wb") as handle:
            handle.write(PDF_BYTES)

        own = self.client.get("/prescriptions/1/document")
        self.assertEqual(own.status_code, 200)
        self.assertIn("attachment", own.headers["Content-Disposition"])
        own.close()

        self.sign_in(user_id=2)
        other = self.client.get("/prescriptions/1/document")
        self.assertEqual(other.status_code, 404)

    def test_document_download_is_not_found_when_the_file_is_missing(self):
        self.sign_in()
        self.model.add(
            1, "Dr. Anjali Rao", "City Hospital", date(2026, 12, 1), [medicine("Aspirin")]
        )

        response = self.client.get("/prescriptions/1/document")

        self.assertEqual(response.status_code, 404)

    def test_details_hides_the_download_link_without_a_document(self):
        self.sign_in()
        self.model.add(
            1,
            "Dr. Anjali Rao",
            "City Hospital",
            date(2026, 12, 1),
            [medicine("Aspirin")],
            file_path=None,
        )

        html = self.client.get("/prescriptions/1").get_data(as_text=True)

        self.assertIn("No document is stored for this prescription.", html)

    def test_details_offers_edit_and_delete_actions(self):
        self.sign_in()
        self.model.add(
            1, "Dr. Anjali Rao", "City Hospital", date(2026, 12, 1), [medicine("Aspirin")]
        )

        html = self.client.get("/prescriptions/1").get_data(as_text=True)

        self.assertIn('href="/prescriptions/1/edit"', html)
        self.assertIn('action="/prescriptions/1/delete"', html)
        self.assertIn('name="csrf_token"', html)

    # Edit

    def test_edit_page_shows_the_stored_values(self):
        self.sign_in()
        self.model.add(
            1,
            "Dr. Anjali Rao",
            "City Hospital",
            date(2026, 12, 1),
            [medicine("Aspirin", "75 mg", "Once daily", "30 days", "After food")],
            notes="Take after food",
        )

        response = self.client.get("/prescriptions/1/edit")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('action="/prescriptions/1/edit"', html)
        self.assertIn('value="Dr. Anjali Rao"', html)
        self.assertIn('value="City Hospital"', html)
        self.assertIn('value="2026-12-01"', html)
        self.assertIn("Take after food", html)
        self.assertIn('value="Aspirin"', html)

    def test_edit_saves_changes_and_keeps_the_existing_document(self):
        self.sign_in()
        self.model.add(
            1,
            "Dr. Anjali Rao",
            "City Hospital",
            date(2026, 12, 1),
            [medicine("Aspirin")],
            file_path="stored.pdf",
        )
        with open(os.path.join(self.upload_dir, "stored.pdf"), "wb") as handle:
            handle.write(PDF_BYTES)

        response = self.edit(
            doctor_name="Dr. Bikram Shah",
            hospital_name="Metro Clinic",
            prescription_date="2026-11-20",
            medicine_name=["Ibuprofen"],
            dosage=["200 mg"],
            frequency=["Twice daily"],
            duration=["5 days"],
            instructions=[""],
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/prescriptions/1", response.headers["Location"])
        saved = self.model.rows[0]
        self.assertEqual(saved["doctor_name"], "Dr. Bikram Shah")
        self.assertEqual(saved["hospital_name"], "Metro Clinic")
        self.assertEqual(saved["prescription_date"], date(2026, 11, 20))
        self.assertEqual(saved["file_path"], "stored.pdf")
        self.assertEqual(
            [row["medicine_name"] for row in saved["medicines"]], ["Ibuprofen"]
        )
        self.assertEqual(saved["medicine_count"], 1)
        self.assertTrue(os.path.exists(os.path.join(self.upload_dir, "stored.pdf")))

    def test_edit_replaces_the_document_and_removes_the_old_one(self):
        self.sign_in()
        self.model.add(
            1,
            "Dr. Anjali Rao",
            "City Hospital",
            date(2026, 12, 1),
            [medicine("Aspirin")],
            file_path="stored.pdf",
        )
        with open(os.path.join(self.upload_dir, "stored.pdf"), "wb") as handle:
            handle.write(PDF_BYTES)

        response = self.edit(document=(io.BytesIO(PNG_BYTES), "photo.png"))

        self.assertEqual(response.status_code, 302)
        stored = self.model.rows[0]["file_path"]
        self.assertTrue(stored.endswith(".png"))
        self.assertNotEqual(stored, "stored.pdf")
        self.assertEqual(os.listdir(self.upload_dir), [stored])

    def test_edit_rejects_invalid_values_and_keeps_the_entered_values(self):
        self.sign_in()
        self.model.add(
            1, "Dr. Anjali Rao", "City Hospital", date(2026, 12, 1), [medicine("Aspirin")]
        )

        response = self.edit(
            doctor_name="",
            hospital_name="Metro Clinic",
            medicine_name=["Ibuprofen"],
            dosage=["200 mg"],
            frequency=[""],
            duration=[""],
            instructions=[""],
        )

        self.assertEqual(response.status_code, 400)
        html = response.get_data(as_text=True)
        self.assertIn('value="Metro Clinic"', html)
        self.assertIn('value="Ibuprofen"', html)
        self.assertEqual(self.model.rows[0]["doctor_name"], "Dr. Anjali Rao")

    def test_edit_rejects_a_document_of_the_wrong_type(self):
        self.sign_in()
        self.model.add(
            1,
            "Dr. Anjali Rao",
            "City Hospital",
            date(2026, 12, 1),
            [medicine("Aspirin")],
            file_path="stored.pdf",
        )

        response = self.edit(document=(io.BytesIO(JPEG_BYTES), "fake.pdf"))

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.model.rows[0]["file_path"], "stored.pdf")
        self.assertEqual(os.listdir(self.upload_dir), [])

    def test_edit_of_another_users_prescription_is_not_found(self):
        self.sign_in(user_id=2)
        self.model.add(
            1, "Dr. Anjali Rao", "City Hospital", date(2026, 12, 1), [medicine("Aspirin")]
        )

        get_response = self.client.get("/prescriptions/1/edit")
        post_response = self.edit()

        self.assertEqual(get_response.status_code, 404)
        self.assertEqual(post_response.status_code, 404)
        self.assertEqual(self.model.rows[0]["doctor_name"], "Dr. Anjali Rao")

    def test_edit_without_a_csrf_token_is_rejected(self):
        self.sign_in()
        self.model.add(
            1, "Dr. Anjali Rao", "City Hospital", date(2026, 12, 1), [medicine("Aspirin")]
        )
        self.app.config["WTF_CSRF_ENABLED"] = True

        response = self.edit(doctor_name="Dr. Bikram Shah")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.model.rows[0]["doctor_name"], "Dr. Anjali Rao")

    # Delete

    def test_delete_removes_the_prescription_its_medicines_and_the_document(self):
        self.sign_in()
        self.model.add(
            1,
            "Dr. Anjali Rao",
            "City Hospital",
            date(2026, 12, 1),
            [medicine("Aspirin")],
            file_path="stored.pdf",
        )
        with open(os.path.join(self.upload_dir, "stored.pdf"), "wb") as handle:
            handle.write(PDF_BYTES)

        response = self.client.post("/prescriptions/1/delete")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/prescriptions", response.headers["Location"])
        self.assertEqual(self.model.rows, [])
        self.assertEqual(os.listdir(self.upload_dir), [])

    def test_delete_without_a_document_still_works(self):
        self.sign_in()
        self.model.add(
            1,
            "Dr. Anjali Rao",
            "City Hospital",
            date(2026, 12, 1),
            [medicine("Aspirin")],
            file_path=None,
        )

        response = self.client.post("/prescriptions/1/delete")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.model.rows, [])

    def test_delete_of_another_users_prescription_is_not_found(self):
        self.sign_in(user_id=2)
        self.model.add(
            1, "Dr. Anjali Rao", "City Hospital", date(2026, 12, 1), [medicine("Aspirin")]
        )

        response = self.client.post("/prescriptions/1/delete")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(len(self.model.rows), 1)

    def test_delete_without_a_csrf_token_is_rejected(self):
        self.sign_in()
        self.model.add(
            1, "Dr. Anjali Rao", "City Hospital", date(2026, 12, 1), [medicine("Aspirin")]
        )
        self.app.config["WTF_CSRF_ENABLED"] = True

        response = self.client.post("/prescriptions/1/delete")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(self.model.rows), 1)

    def test_delete_needs_a_post_request(self):
        self.sign_in()
        self.model.add(
            1, "Dr. Anjali Rao", "City Hospital", date(2026, 12, 1), [medicine("Aspirin")]
        )

        response = self.client.get("/prescriptions/1/delete")

        self.assertEqual(response.status_code, 405)
        self.assertEqual(len(self.model.rows), 1)


class PrescriptionFileTests(unittest.TestCase):
    def setUp(self):
        self.upload_dir = tempfile.mkdtemp(prefix="rx-files-")
        self.addCleanup(shutil.rmtree, self.upload_dir, True)
        patcher = patch("config.PRESCRIPTION_UPLOAD_DIR", self.upload_dir)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_read_document_accepts_the_allowed_formats(self):
        cases = [
            ("scan.pdf", PDF_BYTES, "pdf"),
            ("scan.jpg", JPEG_BYTES, "jpg"),
            ("scan.jpeg", JPEG_BYTES, "jpg"),
            ("scan.png", PNG_BYTES, "png"),
        ]

        for filename, data, expected in cases:
            with self.subTest(filename=filename):
                storage = _file_storage(filename, data)

                self.assertEqual(prescription_files.read_document(storage)[1], expected)

    def test_read_document_rejects_files_that_only_look_valid(self):
        cases = [
            ("notes.txt", b"plain text"),
            ("scan", PDF_BYTES),
            ("fake.pdf", JPEG_BYTES),
            ("fake.png", PDF_BYTES),
            ("empty.pdf", b""),
        ]

        for filename, data in cases:
            with self.subTest(filename=filename):
                with self.assertRaises(prescription_files.UploadError):
                    prescription_files.read_document(_file_storage(filename, data))

    def test_read_document_rejects_a_file_over_the_size_limit(self):
        oversized = PDF_BYTES + b"0" * (5 * 1024 * 1024)

        with self.assertRaises(prescription_files.UploadError):
            prescription_files.read_document(_file_storage("big.pdf", oversized))

    def test_document_path_refuses_to_leave_the_upload_folder(self):
        for stored_name in ("../../config.py", "..\\config.py", "/etc/passwd", ""):
            with self.subTest(stored_name=stored_name):
                self.assertIsNone(prescription_files.document_path(stored_name))

    def test_save_document_writes_a_random_name(self):
        stored_name = prescription_files.save_document(PDF_BYTES, "pdf")

        self.assertTrue(stored_name.endswith(".pdf"))
        self.assertEqual(len(stored_name), len("0" * 32) + len(".pdf"))
        self.assertIsNotNone(prescription_files.document_path(stored_name))

        prescription_files.delete_document(stored_name)
        self.assertIsNone(prescription_files.document_path(stored_name))


def _file_storage(filename, data):
    from werkzeug.datastructures import FileStorage

    return FileStorage(stream=io.BytesIO(data), filename=filename)


if __name__ == "__main__":
    unittest.main()
