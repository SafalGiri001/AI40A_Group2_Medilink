import unittest
from datetime import date
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, patch

from flask import Blueprint, Flask

from app.extensions import csrf
from app.routes.vault_routes import VaultRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_vault_app():
    app = Flask(
        "medilink-vault-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    csrf.init_app(app)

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
            "emergency",
            [
                ("/emergencyfinder", "emergency_finder", "emergency-finder"),
                ("/emergency-support", "emergency_support", "emergency-support"),
                ("/emergency-contact", "emergency_contact", "emergency-contact"),
                ("/emergency-qr", "emergency_qr", "emergency-qr"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint("doctors", [("/doctors", "search", "doctors")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "prescription_records",
            [("/prescriptions", "dashboard", "prescriptions")],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "prescriptions",
            [("/prescription-checker", "checker", "prescription-checker")],
        )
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
    app.register_blueprint(
        _stub_blueprint("dashboard", [("/dashboard", "dashboard", "dashboard")])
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
            "auth",
            [
                ("/login", "login", "login"),
                ("/signup", "signup", "signup"),
                ("/logout", "logout", "logout"),
            ],
        )
    )

    vault_routes = VaultRoutes()
    vault_routes.register()
    app.register_blueprint(vault_routes.bp)

    return app, vault_routes.controller


def _record(record_id, title, record_type, facility, record_date):
    return {
        "id": record_id,
        "user_id": 7,
        "title": title,
        "record_type": record_type,
        "facility": facility,
        "record_date": record_date,
        "file_name": None,
        "file_path": None,
        "ocr_status": "indexed",
        "created_at": None,
    }


class VaultTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_vault_app()
        self.client = self.app.test_client()
        self.vault_model = MagicMock()
        self.prescription_model = MagicMock()
        self.user_model = MagicMock()
        self.controller.vault_model = self.vault_model
        self.controller.prescription_model = self.prescription_model
        self.controller.user_model = self.user_model

        self.records = [
            _record(1, "Blood test report", "Laboratory report", "City Care Hospital", date(2025, 8, 12)),
            _record(2, "Annual health checkup", "Medical report", "Manipal Hospital", date(2025, 8, 2)),
            _record(3, "Dental X-ray", "Diagnostic imaging", "Smile Dental Clinic", date(2025, 5, 14)),
            _record(4, "Chest X-ray report", "Diagnostic imaging", "City Care Hospital", date(2025, 3, 20)),
            _record(5, "Prescription summary", "Prescription record", "Manipal Hospital", date(2025, 2, 11)),
            _record(6, "ECG report", "Medical report", "Norvic International Hospital", date(2025, 1, 28)),
        ]
        self.user_model.find_by_id.return_value = {
            "id": 7,
            "name": "Sasha Koirala",
            "email": "sasha@example.com",
            "role": "user",
        }
        self.vault_model.records_for_user.return_value = self.records
        self.vault_model.records_for_admin.return_value = self.records
        self.vault_model.count_for_user.return_value = 6
        self.vault_model.count_all.return_value = 6
        self.vault_model.indexed_count_for_user.return_value = 6
        self.vault_model.record_types_for_user.return_value = [
            "Diagnostic imaging",
            "Laboratory report",
            "Medical report",
            "Prescription record",
        ]
        self.vault_model.record_types_all.return_value = [
            "Diagnostic imaging",
            "Laboratory report",
            "Medical report",
            "Prescription record",
        ]
        self.vault_model.patient_code_for_user.return_value = "ML-00007"
        self.vault_model.active_share_links.return_value = [
            {"id": 1, "recipient": "Dr. Aarav Shrestha", "scope": "Blood test report", "expires_at": date(2026, 12, 1)},
            {"id": 2, "recipient": "City Care Hospital", "scope": "Medical reports", "expires_at": None},
        ]
        self.vault_model.health_profile_for_user.return_value = {
            "blood_group": "O+",
            "allergies": "Penicillin",
        }
        self.prescription_model.active_for_user.return_value = [
            {"medicine_name": "Atorvastatin", "dosage": "10 mg"},
            {"medicine_name": "Metformin", "dosage": "500 mg"},
        ]

    def _login(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 7
            session["user_name"] = "Sasha Koirala"

    def test_vault_requires_login(self):
        response = self.client.get("/vault")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_vault_page_renders_user_data_from_models(self):
        self._login()
        response = self.client.get("/vault")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertIn("Sasha Koirala", html)
        self.assertIn('class="top-header"', html)
        self.assertIn('id="portalMenu"', html)
        self.assertIn('id="portalMenuHandle"', html)
        self.assertIn("js/portal-menu.js", html)
        self.assertIn('class="portal-shell"', html)
        self.assertIn("Vault Records", html)
        self.assertNotIn("My Health Records", html)
        self.assertIn("6 total records", html)
        self.assertIn("6 documents stored securely", html)
        self.assertNotIn("OCR indexed", html)
        self.assertIn("Includes atorvastatin 10 mg", html)
        self.assertIn("Blood test report", html)
        self.assertIn("Showing 3 of 6 records", html)
        self.assertEqual(html.count('class="vault-record-row"'), 3)
        self.assertIn("O+", html)
        self.assertIn("Penicillin", html)
        self.assertIn("Privacy policy", html)
        self.assertIn("Terms of use", html)
        self.assertIn("View all records", html)
        self.vault_model.records_for_user.assert_called_once_with(
            7, search="", record_type=""
        )

    def test_vault_view_all_shows_every_record(self):
        self._login()
        response = self.client.get("/vault?show=all")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertEqual(html.count('class="vault-record-row"'), 6)
        self.assertIn("Showing 6 of 6 records", html)
        self.assertIn("Show recent only", html)

    def test_vault_search_and_type_filter_are_passed_to_model(self):
        self._login()
        self.vault_model.records_for_user.return_value = [self.records[0]]
        response = self.client.get("/vault?q=blood&type=Laboratory+report")

        self.assertEqual(response.status_code, 200)
        self.vault_model.records_for_user.assert_called_once_with(
            7, search="blood", record_type="Laboratory report"
        )
        html = response.data.decode()
        self.assertIn("1 matching record", html)
        self.assertIn("Showing 1 of 1 record", html)

    def test_upload_record_saves_for_current_user(self):
        self._login()
        response = self.client.post(
            "/vault/upload",
            data={
                "title": "Thyroid panel",
                "record_type": "Laboratory report",
                "facility": "City Care Hospital",
                "record_date": "2025-09-01",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/vault", response.headers["Location"])
        self.vault_model.add_record.assert_called_once_with(
            7,
            "Thyroid panel",
            "Laboratory report",
            "City Care Hospital",
            date(2025, 9, 1),
            ocr_status="stored",
            file_name=None,
            file_path=None,
            file_data=None,
            file_mime=None,
        )

    def test_upload_record_stores_file_bytes_in_database_for_current_user(self):
        self._login()
        response = self.client.post(
            "/vault/upload",
            data={
                "title": "Chest X-ray scan",
                "record_type": "Diagnostic imaging",
                "facility": "City Care Hospital",
                "record_date": "2025-09-02",
                "document": (BytesIO(b"%PDF-1.4 scan data"), "chest-xray.pdf"),
            },
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 302)
        self.vault_model.add_record.assert_called_once_with(
            7,
            "Chest X-ray scan",
            "Diagnostic imaging",
            "City Care Hospital",
            date(2025, 9, 2),
            ocr_status="stored",
            file_name="chest-xray.pdf",
            file_path=None,
            file_data=b"%PDF-1.4 scan data",
            file_mime="application/pdf",
        )

    def test_record_file_downloads_stored_database_bytes(self):
        self._login()
        self.vault_model.record_by_id_for_user.return_value = {
            **self.records[0],
            "file_name": "blood-test.pdf",
            "file_path": None,
        }
        self.vault_model.file_for_record.return_value = {
            "id": 1,
            "file_name": "blood-test.pdf",
            "file_mime": "application/pdf",
            "file_data": b"%PDF-1.4 lab result",
            "file_path": None,
        }

        response = self.client.get("/vault/records/1/file")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, b"%PDF-1.4 lab result")
        self.assertEqual(response.mimetype, "application/pdf")
        self.assertIn("blood-test.pdf", response.headers["Content-Disposition"])
        self.vault_model.file_for_record.assert_called_once_with(1, 7)

    def test_upload_record_rejects_invalid_input_and_file_type(self):
        self._login()
        response = self.client.post(
            "/vault/upload",
            data={
                "title": "",
                "record_type": "Laboratory report",
                "record_date": "2099-01-01",
                "document": (BytesIO(b"hello"), "notes.exe"),
            },
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 302)
        self.vault_model.add_record.assert_not_called()
        with self.client.session_transaction() as session:
            messages = [text for _, text in session.get("_flashes", [])]
        self.assertIn("Record title is required.", messages)
        self.assertIn("Record date cannot be in the future.", messages)
        self.assertIn("Upload a PDF or image file (PNG, JPG, JPEG).", messages)

    def test_create_share_link_saves_active_link(self):
        self._login()
        response = self.client.post(
            "/vault/share-links",
            data={
                "recipient": "Dr. Binita Gurung",
                "scope": "Blood test report",
                "expires_at": "2099-01-01",
            },
        )

        self.assertEqual(response.status_code, 302)
        args = self.vault_model.add_share_link.call_args.args
        self.assertEqual(args[0], 7)
        self.assertEqual(args[1], "Dr. Binita Gurung")
        self.assertEqual(args[2], "Blood test report")
        self.assertGreaterEqual(len(args[3]), 16)
        self.assertEqual(args[4], date(2099, 1, 1))

    def test_create_share_link_requires_recipient(self):
        self._login()
        response = self.client.post("/vault/share-links", data={"recipient": ""})

        self.assertEqual(response.status_code, 302)
        self.vault_model.add_share_link.assert_not_called()

    def test_revoke_share_link_is_scoped_to_current_user(self):
        self._login()
        self.vault_model.revoke_share_link.return_value = True
        response = self.client.post("/vault/share-links/3/revoke")

        self.assertEqual(response.status_code, 302)
        self.vault_model.revoke_share_link.assert_called_once_with(3, 7)

    def test_record_file_returns_404_when_not_owned(self):
        self._login()
        self.vault_model.record_by_id_for_user.return_value = None
        response = self.client.get("/vault/records/12/file")

        self.assertEqual(response.status_code, 404)
        self.vault_model.record_by_id_for_user.assert_called_once_with(12, 7)

    def test_upload_requires_login(self):
        response = self.client.post("/vault/upload", data={"title": "Test"})

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])
        self.vault_model.add_record.assert_not_called()

    def test_export_requires_login(self):
        response = self.client.get("/vault/export")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_export_records_returns_password_protected_pdf_and_logs_audit(self):
        self._login()
        self.vault_model.records_for_user.return_value = [self.records[0]]

        response = self.client.post(
            "/vault/export",
            data={"password": "vault-secret", "record_ids": ["1"]},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "application/pdf")
        self.assertIn("attachment", response.headers["Content-Disposition"])
        self.assertIn("medilink-vault-export-", response.headers["Content-Disposition"])
        self.assertTrue(response.data.startswith(b"%PDF-1.4"))
        self.assertIn(b"/Encrypt", response.data)
        self.assertIn(b"/Filter /Standard", response.data)
        self.assertIn(b"/V 2", response.data)
        self.assertIn(b"/R 3", response.data)
        self.assertNotIn(b"Blood test report", response.data)
        self.vault_model.log_audit.assert_called_once()
        audit_args = self.vault_model.log_audit.call_args.args
        self.assertEqual(audit_args[0], 7)
        self.assertEqual(audit_args[1], "export")
        self.assertEqual(audit_args[3], 1)
        self.assertIn("pdf-encrypted", audit_args[2])

    def test_export_pdf_header_and_bulk_selection_filters(self):
        self._login()
        self.vault_model.records_for_user.return_value = self.records[:2]

        with patch(
            "app.controllers.vault_controller.build_encrypted_pdf",
            return_value=b"%PDF-1.4 encrypted",
        ) as pdf_builder:
            response = self.client.post(
                "/vault/export",
                data={
                    "password": "vault-secret",
                    "record_ids": ["1"],
                    "date_from": "2025-08-01",
                    "date_to": "2025-08-31",
                },
            )

        self.assertEqual(response.status_code, 200)
        kwargs = pdf_builder.call_args.kwargs
        self.assertEqual(kwargs["patient_name"], "Sasha Koirala")
        self.assertEqual(kwargs["patient_identifier"], "ML-00007")
        self.assertTrue(kwargs["generated_at"])
        self.assertEqual(len(kwargs["rows"]), 1)
        self.assertEqual(kwargs["rows"][0][0], "Blood test report")
        self.assertEqual(pdf_builder.call_args.args[0], "vault-secret")
        self.vault_model.log_audit.assert_called_once()
        self.assertEqual(self.vault_model.log_audit.call_args.args[3], 1)

    def test_export_requires_a_password(self):
        self._login()
        response = self.client.post("/vault/export", data={"record_ids": ["1"]})

        self.assertEqual(response.status_code, 302)
        self.vault_model.log_audit.assert_not_called()
        with self.client.session_transaction() as session:
            messages = [text for _, text in session.get("_flashes", [])]
        self.assertIn("Enter a password to protect the PDF export.", messages)

    def test_export_bulk_selection_rejects_empty_selection(self):
        self._login()
        response = self.client.post(
            "/vault/export",
            data={"password": "vault-secret", "bulk_selection": "1"},
        )

        self.assertEqual(response.status_code, 302)
        self.vault_model.log_audit.assert_not_called()
        with self.client.session_transaction() as session:
            messages = [text for _, text in session.get("_flashes", [])]
        self.assertIn("Select at least one record to export.", messages)

    def test_vault_page_shows_export_modal_preserving_filters(self):
        self._login()
        self.vault_model.records_for_user.return_value = [self.records[0]]

        response = self.client.get("/vault?q=blood&type=Laboratory+report")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertIn("vault-export-btn", html)
        self.assertIn('action="/vault/export"', html)
        self.assertIn('name="q" value="blood"', html)
        self.assertIn('name="type" value="Laboratory report"', html)
        self.assertIn("exportVaultModal", html)
        self.assertIn('name="password"', html)
        self.assertIn('name="date_from"', html)
        self.assertIn("Export", html)

    def test_vault_page_links_download_for_records_stored_in_database(self):
        self._login()
        stored = dict(self.records[0])
        stored.update({"file_name": "blood-test.pdf", "file_path": None})
        self.vault_model.records_for_user.return_value = [stored]

        response = self.client.get("/vault")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertIn('data-record-file="/vault/records/1/file"', html)
        self.assertIn('data-record-preview="/vault/records/1/preview"', html)

    def test_vault_update_controls_are_admin_only(self):
        self._login()
        response = self.client.get("/vault")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertNotIn("detailUpdateBtn", html)
        self.assertNotIn("updateRecordModal", html)

        self.user_model.find_by_id.return_value = {
            "id": 7,
            "name": "Sasha Koirala",
            "email": "sasha@example.com",
            "role": "admin",
        }
        response = self.client.get("/vault")

        html = response.data.decode()
        self.assertIn("detailUpdateBtn", html)
        self.assertIn("updateRecordModal", html)

    def test_update_record_rejects_non_admin_users(self):
        self._login()
        response = self.client.post(
            "/vault/records/1/update",
            data={
                "title": "Updated title",
                "record_type": "Laboratory report",
                "facility": "City Care Hospital",
                "record_date": "2025-09-01",
            },
        )

        self.assertEqual(response.status_code, 403)
        self.vault_model.update_record.assert_not_called()

    def test_update_record_updates_metadata_for_admin(self):
        self._login()
        self.user_model.find_by_id.return_value = {
            "id": 7,
            "name": "Sasha Koirala",
            "email": "sasha@example.com",
            "role": "admin",
        }
        self.vault_model.record_by_id_for_user.return_value = self.records[0]

        response = self.client.post(
            "/vault/records/1/update",
            data={
                "title": "Updated blood report",
                "record_type": "Laboratory report",
                "facility": "City Care Hospital",
                "record_date": "2025-09-01",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.vault_model.update_record.assert_called_once_with(
            1,
            7,
            "Updated blood report",
            "Laboratory report",
            "City Care Hospital",
            date(2025, 9, 1),
            file_name=None,
            file_data=None,
            file_mime=None,
        )

    def test_update_record_can_replace_file_for_admin(self):
        self._login()
        self.user_model.find_by_id.return_value = {
            "id": 7,
            "name": "Sasha Koirala",
            "email": "sasha@example.com",
            "role": "admin",
        }
        self.vault_model.record_by_id_for_user.return_value = self.records[0]

        response = self.client.post(
            "/vault/records/1/update",
            data={
                "title": "Updated blood report",
                "record_type": "Laboratory report",
                "facility": "City Care Hospital",
                "record_date": "2025-09-01",
                "document": (BytesIO(b"%PDF-1.4 new report"), "updated.pdf"),
            },
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 302)
        args = self.vault_model.update_record.call_args
        self.assertEqual(args.args[0], 1)
        self.assertEqual(args.args[1], 7)
        self.assertEqual(args.kwargs["file_name"], "updated.pdf")
        self.assertEqual(args.kwargs["file_data"], b"%PDF-1.4 new report")
        self.assertEqual(args.kwargs["file_mime"], "application/pdf")

    def test_admin_can_update_another_users_record(self):
        self._login()
        self.user_model.find_by_id.return_value = {
            "id": 7,
            "name": "Sasha Koirala",
            "email": "sasha@example.com",
            "role": "admin",
        }
        other_user_record = dict(self.records[0])
        other_user_record.update({"id": 42, "user_id": 99})
        self.vault_model.record_by_id_for_user.return_value = None
        self.vault_model.record_by_id.return_value = other_user_record

        response = self.client.post(
            "/vault/records/42/update",
            data={
                "title": "Admin corrected title",
                "record_type": "Medical report",
                "facility": "City Care Hospital",
                "record_date": "2025-08-12",
            },
        )

        self.assertEqual(response.status_code, 302)
        args = self.vault_model.update_record.call_args.args
        self.assertEqual(args[0], 42)
        self.assertEqual(args[1], 99)
        self.assertEqual(args[2], "Admin corrected title")

    def test_upload_rejects_webp_even_with_valid_image_bytes(self):
        self._login()
        webp_bytes = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 20
        response = self.client.post(
            "/vault/upload",
            data={
                "title": "Webp scan",
                "record_type": "Diagnostic imaging",
                "record_date": "2025-09-01",
                "document": (BytesIO(webp_bytes), "scan.webp"),
            },
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 302)
        self.vault_model.add_record.assert_not_called()
        with self.client.session_transaction() as session:
            messages = [text for _, text in session.get("_flashes", [])]
        self.assertIn("Upload a PDF or image file (PNG, JPG, JPEG).", messages)

    def test_upload_rejects_extension_and_magic_byte_mismatch(self):
        self._login()
        response = self.client.post(
            "/vault/upload",
            data={
                "title": "Renamed PDF",
                "record_type": "Medical report",
                "record_date": "2025-09-01",
                "document": (BytesIO(b"%PDF-1.4 hidden pdf"), "report.png"),
            },
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 302)
        self.vault_model.add_record.assert_not_called()
        with self.client.session_transaction() as session:
            messages = [text for _, text in session.get("_flashes", [])]
        self.assertIn("The file content does not match its extension.", messages)

    def test_upload_rejects_file_that_fails_malware_scan(self):
        self._login()
        eicar = (
            b"%PDF-1.4\nX5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-"
            b"ANTIVIRUS-TEST-FILE!$H+H*"
        )
        response = self.client.post(
            "/vault/upload",
            data={
                "title": "Malware sample",
                "record_type": "Medical report",
                "record_date": "2025-09-01",
                "document": (BytesIO(eicar), "sample.pdf"),
            },
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 302)
        self.vault_model.add_record.assert_not_called()
        with self.client.session_transaction() as session:
            messages = [text for _, text in session.get("_flashes", [])]
        self.assertIn(
            "The uploaded file failed the malware scan and was not stored.",
            messages,
        )

    def test_record_preview_is_served_inline(self):
        self._login()
        self.vault_model.record_by_id_for_user.return_value = self.records[0]
        self.vault_model.file_for_record.return_value = {
            "id": 1,
            "file_name": "scan.png",
            "file_mime": "image/png",
            "file_data": b"\x89PNG\r\n\x1a\npreview",
            "file_path": None,
        }

        response = self.client.get("/vault/records/1/preview")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/png")
        disposition = response.headers.get("Content-Disposition", "")
        self.assertNotIn("attachment", disposition)

    def test_owner_can_delete_own_record(self):
        self._login()
        self.vault_model.record_by_id_for_user.return_value = self.records[0]

        response = self.client.post("/vault/records/1/delete")

        self.assertEqual(response.status_code, 302)
        self.vault_model.delete_record.assert_called_once_with(1, 7)

    def test_delete_record_is_scoped_to_owner(self):
        self._login()
        self.vault_model.record_by_id_for_user.return_value = None

        response = self.client.post("/vault/records/99/delete")

        self.assertEqual(response.status_code, 404)
        self.vault_model.delete_record.assert_not_called()

    def test_admin_can_delete_another_users_record(self):
        self._login()
        self.user_model.find_by_id.return_value = {
            "id": 7,
            "name": "Sasha Koirala",
            "email": "sasha@example.com",
            "role": "admin",
        }
        self.vault_model.record_by_id_for_user.return_value = None
        self.vault_model.record_by_id.return_value = {
            **self.records[0],
            "id": 42,
            "user_id": 99,
        }

        response = self.client.post("/vault/records/42/delete")

        self.assertEqual(response.status_code, 302)
        self.vault_model.delete_record.assert_called_once_with(42, 99)

    def test_share_link_token_opens_public_shared_view(self):
        self.vault_model.share_link_by_token.return_value = {
            "id": 5,
            "user_id": 7,
            "recipient": "Dr. Aarav Shrestha",
            "scope": "All vault records",
            "access_token": "token-123",
            "expires_at": date(2099, 1, 1),
            "is_active": 1,
        }
        self.user_model.find_by_id.return_value = {"name": "Sasha Koirala"}
        shared_record = dict(self.records[0])
        shared_record.update({"file_name": "blood-test.pdf", "file_mime": "application/pdf"})
        self.vault_model.records_for_share.return_value = [shared_record]

        response = self.client.get("/vault/shared/token-123")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertIn("Blood test report", html)
        self.assertIn("Dr. Aarav Shrestha", html)
        self.assertIn("/vault/shared/token-123/records/1/file", html)

    def test_expired_share_link_is_rejected(self):
        self.vault_model.share_link_by_token.return_value = {
            "id": 5,
            "user_id": 7,
            "recipient": "Dr. Aarav Shrestha",
            "scope": "All vault records",
            "access_token": "token-123",
            "expires_at": date(2020, 1, 1),
            "is_active": 1,
        }

        response = self.client.get("/vault/shared/token-123")

        self.assertEqual(response.status_code, 410)
        self.vault_model.records_for_share.assert_not_called()

    def test_unknown_share_token_is_not_found(self):
        self.vault_model.share_link_by_token.return_value = None

        response = self.client.get("/vault/shared/missing-token")

        self.assertEqual(response.status_code, 404)

    def test_shared_record_file_downloads_with_valid_token(self):
        self.vault_model.share_link_by_token.return_value = {
            "id": 5,
            "user_id": 7,
            "recipient": "Dr. Aarav Shrestha",
            "scope": "All vault records",
            "access_token": "token-123",
            "expires_at": date(2099, 1, 1),
        }
        self.vault_model.records_for_share.return_value = [self.records[0]]
        self.vault_model.file_for_record.return_value = {
            "id": 1,
            "file_name": "blood-test.pdf",
            "file_mime": "application/pdf",
            "file_data": b"%PDF-1.4 shared",
            "file_path": None,
        }

        response = self.client.get("/vault/shared/token-123/records/1/file")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, b"%PDF-1.4 shared")
        self.vault_model.file_for_record.assert_called_once_with(1, 7)

    def test_vault_page_exposes_share_url_and_copy_button(self):
        self._login()
        self.vault_model.active_share_links.return_value = [
            {
                "id": 1,
                "recipient": "Dr. Aarav Shrestha",
                "scope": "All vault records",
                "access_token": "token-abc",
                "expires_at": None,
            }
        ]

        response = self.client.get("/vault")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertIn("/vault/shared/token-abc", html)
        self.assertIn("data-copy-link", html)
        self.assertIn("Copy link", html)

    def test_vault_page_has_no_verified_tag_or_ocr_claims(self):
        self._login()
        response = self.client.get("/vault")

        html = response.data.decode()
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Verified emergency tag", html)
        self.assertNotIn("OCR", html)
        self.assertIn("File status", html)
        self.assertIn("Preview", html)
        self.assertIn("Delete", html)
        self.assertIn('accept=".pdf,.png,.jpg,.jpeg"', html)


if __name__ == "__main__":
    unittest.main()
