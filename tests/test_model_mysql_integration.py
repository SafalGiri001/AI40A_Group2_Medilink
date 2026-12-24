import unittest
import uuid
from datetime import date, timedelta
from unittest.mock import patch

from flask import Flask, g
from werkzeug.security import check_password_hash

import config
from app.models.base_model import BaseModel
from app.models.conflict_override_model import ConflictOverrideModel
from app.models.database import (
    Database,
    _check_schema_conflict,
    _ensure_foreign_key,
    _ensure_unique_key,
    close_request_connection,
)
from app.models.doctor_model import DoctorModel
from app.models.emergency_contact_model import EmergencyContactModel
from app.models.prescription_model import PrescriptionModel
from app.models.user_model import UserModel
from app.models.vault_model import VaultModel


_MYSQL_STATE = None


def _mysql_status():
    global _MYSQL_STATE
    if _MYSQL_STATE is None:
        try:
            db = Database()
            try:
                db.fetch_one("SELECT 1")
                _MYSQL_STATE = (True, "")
            finally:
                db.close()
        except Exception as exc:
            _MYSQL_STATE = (False, f"{type(exc).__name__}: {exc}")
    return _MYSQL_STATE


class MySQLIntegrationTestCase(unittest.TestCase):
    REQUIRED_TABLES = (
        "users",
        "patients",
        "vault_records",
        "prescriptions",
        "prescription_medicines",
        "patient_health_profiles",
        "conflict_overrides",
        "emergency_contacts",
        "hospitals",
        "doctors",
        "doctor_slots",
        "doctor_reviews",
        "doctor_specialties",
        "doctor_education",
        "doctor_insurances",
        "appointments",
        "trauma_centers",
        "mfa_codes",
        "password_reset_tokens",
        "calendar_events",
    )

    @classmethod
    def setUpClass(cls):
        ready, reason = _mysql_status()
        if not ready:
            raise unittest.SkipTest(f"MySQL is not available: {reason}")
        db = Database()
        try:
            missing = [
                table
                for table in cls.REQUIRED_TABLES
                if not Database._table_exists(db, table)
            ]
        finally:
            db.close()
        if missing:
            raise unittest.SkipTest(
                "MediLink tables are missing; run setup_db.py first: " + ", ".join(missing)
            )

    def setUp(self):
        db = Database()
        try:
            self.user_id = db.execute(
                "INSERT INTO users (name, email, password, role) "
                "VALUES (%s, %s, %s, 'user')",
                (
                    "Integration Test User",
                    f"integration-{uuid.uuid4().hex}@example.test",
                    "not-a-real-password-hash",
                ),
            )
        finally:
            db.close()

    def tearDown(self):
        db = Database()
        try:
            db.execute("DELETE FROM patients WHERE user_id = %s", (self.user_id,))
            db.execute("DELETE FROM users WHERE id = %s", (self.user_id,))
        finally:
            db.close()


class DatabaseMySQLTests(MySQLIntegrationTestCase):
    def test_connection_query_helpers_and_request_scope(self):
        db = Database()
        try:
            row = db.fetch_one("SELECT %s AS answer", (42,))
            self.assertEqual(row["answer"], 42)
            rows = db.fetch_all("SELECT 1 AS n UNION ALL SELECT 2 AS n ORDER BY n")
            self.assertEqual([item["n"] for item in rows], [1, 2])
        finally:
            db.close()

        app = Flask(__name__)
        with app.app_context():
            first = Database()
            second = Database()
            connection = g.database_connection
            self.assertTrue(connection.open)
            self.assertIs(first._Database__connection, second._Database__connection)

            first.close()
            self.assertTrue(connection.open)

            close_request_connection()
            self.assertNotIn("database_connection", g)
            self.assertFalse(connection.open)

    def test_execute_rolls_back_and_raises_on_database_error(self):
        db = Database()
        try:
            with self.assertRaises(Exception):
                db.execute("UPDATE missing_table_for_error_test SET value = 1")
            self.assertEqual(db.fetch_one("SELECT 1 AS ok")["ok"], 1)
        finally:
            db.close()

    def test_transaction_rolls_back_and_commits(self):
        marker = f"rollback-{uuid.uuid4().hex}@example.test"
        db = Database()
        try:
            with self.assertRaises(RuntimeError):
                with db.transaction():
                    db.execute(
                        "INSERT INTO users (name, email, password, role) "
                        "VALUES ('Rollback User', %s, 'x', 'user')",
                        (marker,),
                    )
                    raise RuntimeError("force rollback")
            self.assertIsNone(
                db.fetch_one("SELECT id FROM users WHERE email = %s", (marker,))
            )

            with db.transaction():
                user_id = db.execute(
                    "INSERT INTO users (name, email, password, role) "
                    "VALUES ('Commit User', %s, 'x', 'user')",
                    (marker,),
                )
                db.execute(
                    "UPDATE users SET name = %s WHERE id = %s",
                    ("Committed User", user_id),
                )
            row = db.fetch_one("SELECT name FROM users WHERE id = %s", (user_id,))
            self.assertEqual(row["name"], "Committed User")
            db.execute("DELETE FROM users WHERE id = %s", (user_id,))
        finally:
            db.execute("DELETE FROM users WHERE email = %s", (marker,))
            db.close()

    def test_schema_helpers_and_create_tables_are_idempotent(self):
        db = Database()
        try:
            self.assertIsNone(_check_schema_conflict(db))
            Database.ensure_trauma_centers_schema(db)
            Database._ensure_columns(db, "users", {"email": "VARCHAR(100) NOT NULL"})
            _ensure_unique_key(db, "users", "email", "email")
            self.assertTrue(Database._table_exists(db, "vault_records"))
            self.assertTrue(Database._column_exists(db, "vault_records", "file_data"))
            _ensure_foreign_key(
                db, "doctor_reviews", "fk_reviews_user", "user_id", "users"
            )
        finally:
            db.close()

        Database.ensure_trauma_centers_schema()
        Database.ensure_hospital_columns()

        with patch.object(config, "ADMIN_EMAIL", None), patch.object(
            config, "ADMIN_PASSWORD", None
        ):
            Database.create_tables()
            Database.create_tables()

        db = Database()
        try:
            for table in (
                "users",
                "vault_records",
                "vault_share_links",
                "patient_health_profiles",
                "prescriptions",
                "prescription_medicines",
                "trauma_centers",
            ):
                with self.subTest(table=table):
                    self.assertTrue(Database._table_exists(db, table))
            for column in ("services", "departments", "facilities"):
                with self.subTest(hospital_column=column):
                    self.assertTrue(Database._column_exists(db, "hospitals", column))
        finally:
            db.close()

    def test_admin_bootstrap_creates_admin_account_once(self):
        email = f"admin-{uuid.uuid4().hex}@example.test"
        with patch.object(config, "ADMIN_EMAIL", email), patch.object(
            config, "ADMIN_PASSWORD", "AdminPass123!"
        ):
            Database.create_tables()
            Database.create_tables()

        db = Database()
        try:
            rows = db.fetch_all(
                "SELECT name, role, password FROM users WHERE email = %s",
                (email,),
            )
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["name"], "Admin")
            self.assertEqual(rows[0]["role"], "admin")
            self.assertTrue(check_password_hash(rows[0]["password"], "AdminPass123!"))
        finally:
            db.execute("DELETE FROM users WHERE email = %s", (email,))
            db.close()


class VaultModelMySQLTests(MySQLIntegrationTestCase):
    def setUp(self):
        super().setUp()
        self.vault = VaultModel()

    def test_records_crud_search_filters_and_files(self):
        older_id = self.vault.add_record(
            self.user_id,
            "Blood Panel",
            "Lab report",
            "City Lab",
            "2026-12-01",
            ocr_status="stored",
            file_name="blood.pdf",
            file_path="vault/owner/blood.pdf",
            file_data=b"%PDF-1.4 test",
            file_mime="application/pdf",
        )
        newer_id = self.vault.add_record(
            self.user_id,
            "Allergy Note",
            "Prescription",
            None,
            "2026-12-10",
            file_name="note.txt",
            file_path="vault/owner/note.txt",
        )

        records = self.vault.records_for_user(self.user_id)
        self.assertEqual([row["id"] for row in records], [newer_id, older_id])
        self.assertNotIn("file_data", records[0])

        self.assertEqual(
            [row["id"] for row in self.vault.records_for_user(self.user_id, search="Blood")],
            [older_id],
        )
        self.assertEqual(
            [row["id"] for row in self.vault.records_for_user(self.user_id, search="City Lab")],
            [older_id],
        )
        self.assertEqual(
            [
                row["id"]
                for row in self.vault.records_for_user(
                    self.user_id, record_type="Prescription"
                )
            ],
            [newer_id],
        )
        self.assertEqual(self.vault.count_for_user(self.user_id), 2)
        self.assertGreaterEqual(self.vault.count_all(), 2)
        self.assertEqual(
            self.vault.record_types_for_user(self.user_id), ["Lab report", "Prescription"]
        )
        self.assertIn("Lab report", self.vault.record_types_all())

        own_record = self.vault.record_by_id_for_user(older_id, self.user_id)
        self.assertEqual(own_record["title"], "Blood Panel")
        self.assertIsNone(self.vault.record_by_id_for_user(older_id, self.user_id + 100000))
        self.assertEqual(self.vault.record_by_id(older_id)["id"], older_id)

        stored_file = self.vault.file_for_record(older_id, self.user_id)
        self.assertEqual(stored_file["file_data"], b"%PDF-1.4 test")
        self.assertEqual(stored_file["file_mime"], "application/pdf")

        self.assertFalse(
            self.vault.update_record(
                older_id,
                self.user_id + 100000,
                "Wrong Owner",
                "Lab report",
                "City Lab",
                "2026-12-02",
            )
        )
        self.assertTrue(
            self.vault.update_record(
                older_id,
                self.user_id,
                "Updated Blood Panel",
                "Lab report",
                "City Lab",
                "2026-12-02",
                file_name="updated.pdf",
                file_data=b"updated bytes",
                file_mime="application/pdf",
            )
        )
        updated = self.vault.file_for_record(older_id, self.user_id)
        self.assertEqual(updated["file_name"], "updated.pdf")
        self.assertEqual(updated["file_data"], b"updated bytes")
        self.assertIsNone(
            self.vault.record_by_id(older_id)["file_path"]
        )

        self.assertTrue(
            self.vault.update_record(
                older_id,
                self.user_id,
                "Updated Again",
                "Lab report",
                "City Lab",
                "2026-12-03",
            )
        )
        kept = self.vault.file_for_record(older_id, self.user_id)
        self.assertEqual(kept["file_data"], b"updated bytes")

        self.assertTrue(self.vault.delete_record(older_id, self.user_id))
        self.assertIsNone(self.vault.record_by_id(older_id))
        self.assertEqual(self.vault.count_for_user(self.user_id), 1)

        self.assertEqual(self.vault.table, "vault_records")
        self.assertEqual(self.vault.find_by_id(newer_id)["title"], "Allergy Note")

    def test_share_links_scoped_records_health_profile_patient_and_audit(self):
        lab_id = self.vault.add_record(
            self.user_id, "Blood Panel", "Lab report", "City Lab", "2026-12-01"
        )
        self.vault.add_record(
            self.user_id, "Scan", "Imaging", "City Hospital", "2026-12-05"
        )

        profile = self.vault.health_profile_for_user(self.user_id)
        self.assertEqual(profile["blood_group"], "Not recorded")
        self.assertEqual(profile["allergies"], "None recorded")

        db = Database()
        try:
            db.execute(
                "INSERT INTO patient_health_profiles "
                "(user_id, blood_group, allergies, updated_at) "
                "VALUES (%s, %s, %s, NOW())",
                (self.user_id, "O+", "Penicillin"),
            )
        finally:
            db.close()
        profile = self.vault.health_profile_for_user(self.user_id)
        self.assertEqual(profile["blood_group"], "O+")
        self.assertEqual(profile["allergies"], "Penicillin")

        self.assertIsNone(self.vault.patient_code_for_user(self.user_id))
        db = Database()
        try:
            db.execute(
                "INSERT INTO patients (user_id, patient_code, full_name) "
                "VALUES (%s, %s, %s)",
                (self.user_id, f"PT-{uuid.uuid4().hex[:10]}", "Test Patient"),
            )
        finally:
            db.close()
        self.assertTrue(self.vault.patient_code_for_user(self.user_id).startswith("PT-"))

        all_token = uuid.uuid4().hex
        scoped_token = uuid.uuid4().hex
        all_link_id = self.vault.add_share_link(
            self.user_id, "Dr. A", "All vault records", all_token, "2026-12-31"
        )
        scoped_link_id = self.vault.add_share_link(
            self.user_id, "Dr. B", "Lab reports", scoped_token
        )
        links = self.vault.active_share_links(self.user_id)
        self.assertEqual({link["id"] for link in links}, {all_link_id, scoped_link_id})

        all_link = self.vault.share_link_by_token(all_token)
        self.assertEqual(all_link["recipient"], "Dr. A")
        self.assertEqual(len(self.vault.records_for_share(all_link)), 2)

        scoped_link = self.vault.share_link_by_token(scoped_token)
        scoped_records = self.vault.records_for_share(scoped_link)
        self.assertEqual([row["id"] for row in scoped_records], [lab_id])

        self.assertTrue(self.vault.revoke_share_link(scoped_link_id, self.user_id))
        self.assertFalse(self.vault.revoke_share_link(scoped_link_id, self.user_id))
        self.assertIsNone(self.vault.share_link_by_token(scoped_token))
        self.assertEqual(
            [link["id"] for link in self.vault.active_share_links(self.user_id)],
            [all_link_id],
        )

        audit_id = self.vault.log_audit(
            self.user_id, "share_view", "x" * 600, record_count=2
        )
        logs = self.vault.audit_logs_for_user(self.user_id)
        self.assertEqual(logs[0]["id"], audit_id)
        self.assertEqual(logs[0]["action"], "share_view")
        self.assertEqual(logs[0]["record_count"], 2)
        self.assertEqual(len(logs[0]["detail"]), 500)

    def test_records_for_admin_filters_search_and_type(self):
        older_id = self.vault.add_record(
            self.user_id,
            "Admin Search Blood",
            "Lab report",
            "City Lab",
            "2026-12-01",
        )
        newer_id = self.vault.add_record(
            self.user_id,
            "Admin Search Allergy",
            "Prescription",
            None,
            "2026-12-10",
        )

        rows = self.vault.records_for_admin(search="Admin Search")
        ids = [int(row["id"]) for row in rows]
        self.assertIn(older_id, ids)
        self.assertIn(newer_id, ids)
        self.assertEqual(rows[0]["owner_name"], "Integration Test User")

        filtered = self.vault.records_for_admin(
            search="Admin Search", record_type="Prescription"
        )
        self.assertEqual([int(row["id"]) for row in filtered], [newer_id])
        lab_only = self.vault.records_for_admin(
            search="Admin Search Blood", record_type="Lab report"
        )
        self.assertEqual([int(row["id"]) for row in lab_only], [older_id])


class PrescriptionModelMySQLTests(MySQLIntegrationTestCase):
    def setUp(self):
        super().setUp()
        self.rx = PrescriptionModel()

    @staticmethod
    def medicine(name, dosage="500 mg"):
        return {
            "medicine_name": name,
            "dosage": dosage,
            "frequency": "Twice daily",
            "duration": "5 days",
            "instructions": "After food",
        }

    def test_prescription_records_lifecycle_search_and_summary(self):
        first_id = self.rx.create(
            self.user_id,
            "Dr. A",
            "City Hospital",
            "2026-12-01",
            "rx/owner/first.pdf",
            "First note",
            [self.medicine("Paracetamol"), self.medicine("Cetirizine", "10 mg")],
        )
        second_id = self.rx.create(
            self.user_id,
            "Dr. B",
            "Community Clinic",
            "2026-12-10",
            None,
            "",
            [self.medicine("Omeprazole", "20 mg")],
        )
        db = Database()
        try:
            db.execute(
                "UPDATE prescriptions SET status = 'inactive' WHERE id = %s",
                (second_id,),
            )
        finally:
            db.close()

        listed = self.rx.list_for_user(self.user_id)
        self.assertEqual([row["id"] for row in listed], [second_id, first_id])
        self.assertEqual([row["medicine_count"] for row in listed], [1, 2])

        self.assertEqual(
            [row["id"] for row in self.rx.list_for_user(self.user_id, search="Paracetamol")],
            [first_id],
        )
        self.assertEqual(
            [row["id"] for row in self.rx.list_for_user(self.user_id, search="City")],
            [first_id],
        )
        self.assertEqual(
            [
                row["id"]
                for row in self.rx.list_for_user(
                    self.user_id, date_from="2026-12-05", date_to="2026-12-31"
                )
            ],
            [second_id],
        )

        detail = self.rx.get_for_user(self.user_id, first_id)
        self.assertEqual(detail["doctor_name"], "Dr. A")
        self.assertEqual(
            [item["medicine_name"] for item in detail["medicines"]],
            ["Paracetamol", "Cetirizine"],
        )
        self.assertIsNone(self.rx.get_for_user(self.user_id + 100000, first_id))

        summary = self.rx.summary_for_user(self.user_id)
        self.assertEqual(summary["total_prescriptions"], 2)
        self.assertEqual(summary["total_medicines"], 3)
        self.assertEqual(str(summary["latest_date"]), "2026-12-10")

        self.assertEqual(self.rx.table, "prescriptions")
        self.assertEqual(self.rx.find_by_id(first_id)["id"], first_id)

        self.assertFalse(
            self.rx.update(
                self.user_id + 100000,
                first_id,
                "Wrong Owner",
                "Nowhere",
                "2026-12-02",
                None,
                "",
                [self.medicine("Ibuprofen")],
            )
        )
        self.assertTrue(
            self.rx.update(
                self.user_id,
                first_id,
                "Dr. Updated",
                "City Hospital",
                "2026-12-03",
                "rx/owner/updated.pdf",
                "Updated note",
                [self.medicine("Ibuprofen", "400 mg")],
            )
        )
        detail = self.rx.get_for_user(self.user_id, first_id)
        self.assertEqual(detail["doctor_name"], "Dr. Updated")
        self.assertEqual(detail["file_path"], "rx/owner/updated.pdf")
        self.assertEqual(
            [item["medicine_name"] for item in detail["medicines"]], ["Ibuprofen"]
        )

        self.assertFalse(self.rx.delete(self.user_id + 100000, first_id))
        self.assertEqual(self.rx.delete(self.user_id, first_id), "rx/owner/updated.pdf")
        self.assertIsNone(self.rx.get_for_user(self.user_id, first_id))
        db = Database()
        try:
            remaining = db.fetch_one(
                "SELECT COUNT(*) AS total FROM prescription_medicines "
                "WHERE prescription_id = %s",
                (first_id,),
            )["total"]
        finally:
            db.close()
        self.assertEqual(remaining, 0)
        self.assertEqual(self.rx.delete(self.user_id, second_id), "")

    def test_checker_reads_and_failed_create_rolls_back(self):
        active_id = self.rx.create(
            self.user_id,
            "Dr. Active",
            "City Hospital",
            "2026-12-01",
            None,
            "",
            [self.medicine("Paracetamol"), self.medicine("Cetirizine", "10 mg")],
        )
        inactive_id = self.rx.create(
            self.user_id,
            "Dr. Inactive",
            "City Hospital",
            "2026-12-10",
            None,
            "",
            [self.medicine("Omeprazole", "20 mg")],
        )
        db = Database()
        try:
            db.execute(
                "UPDATE prescriptions SET status = 'inactive' WHERE id = %s",
                (inactive_id,),
            )
        finally:
            db.close()

        all_medicines = self.rx.for_user(self.user_id)
        self.assertEqual(len(all_medicines), 3)
        self.assertEqual(all_medicines[0]["prescribed_by"], "Dr. Inactive")
        self.assertEqual(all_medicines[-1]["prescribed_by"], "Dr. Active")

        active_medicines = self.rx.active_for_user(self.user_id)
        self.assertEqual(len(active_medicines), 2)
        self.assertEqual(
            {row["medicine_name"] for row in active_medicines},
            {"Paracetamol", "Cetirizine"},
        )
        self.assertEqual(active_medicines[0]["user_id"], self.user_id)
        self.assertEqual({row["prescribed_by"] for row in active_medicines}, {"Dr. Active"})
        self.assertEqual(self.rx.list_for_user(self.user_id)[1]["id"], active_id)

        bad_doctor = f"Broken-{uuid.uuid4().hex}"
        with self.assertRaises(KeyError):
            self.rx.create(
                self.user_id,
                bad_doctor,
                "City Hospital",
                "2026-12-12",
                None,
                "",
                [{"medicine_name": "Incomplete"}],
            )
        db = Database()
        try:
            count = db.fetch_one(
                "SELECT COUNT(*) AS total FROM prescriptions "
                "WHERE user_id = %s AND doctor_name = %s",
                (self.user_id, bad_doctor),
            )["total"]
        finally:
            db.close()
        self.assertEqual(count, 0)


class _UserTableModel(BaseModel):
    @property
    def table(self):
        return "users"


class BaseModelMySQLTests(MySQLIntegrationTestCase):
    def test_crud_helpers_and_identifier_validation(self):
        model = _UserTableModel()
        self.assertEqual(model.table, "users")

        db = Database()
        try:
            email = db.fetch_one(
                "SELECT email FROM users WHERE id = %s", (self.user_id,)
            )["email"]
        finally:
            db.close()

        row = model.find_by_id(self.user_id)
        self.assertEqual(row["email"], email)
        self.assertEqual(int(model.find_by("email", email)["id"]), self.user_id)
        with self.assertRaises(ValueError):
            model.find_by("email; DROP TABLE users", email)

        rows = model.find_all("id")
        self.assertIn(self.user_id, [int(item["id"]) for item in rows])
        with self.assertRaises(ValueError):
            model.find_all("id DESC; DROP TABLE users")
        self.assertGreaterEqual(int(model.count_all()), 1)

        db = Database()
        try:
            temp_id = db.execute(
                "INSERT INTO users (name, email, password, role) "
                "VALUES (%s, %s, %s, 'user')",
                (
                    "Delete Me",
                    f"delete-me-{uuid.uuid4().hex}@example.test",
                    "not-a-real-password-hash",
                ),
            )
        finally:
            db.close()
        model.delete_by_id(temp_id)
        self.assertIsNone(model.find_by_id(temp_id))


class ConflictOverrideModelMySQLTests(MySQLIntegrationTestCase):
    def test_create_and_recent_for_user_round_trip(self):
        model = ConflictOverrideModel()
        self.assertEqual(model.table, "conflict_overrides")
        medicines = [{"name": "Warfarin"}, {"name": "Aspirin"}]
        alerts = [{"severity": "high", "message": "Bleeding risk"}]

        first_id = model.create(
            self.user_id,
            self.user_id,
            "doctor",
            medicines,
            alerts,
            "Reviewed by attending doctor",
        )
        second_id = model.create(
            self.user_id,
            self.user_id,
            "pharmacist",
            None,
            None,
            "No medicine data supplied",
        )

        rows = model.recent_for_user(self.user_id)
        self.assertEqual([row["id"] for row in rows], [second_id, first_id])
        self.assertEqual(rows[1]["medicines"], medicines)
        self.assertEqual(rows[1]["alerts"], alerts)
        self.assertEqual(rows[1]["justification"], "Reviewed by attending doctor")
        self.assertEqual(rows[0]["medicines"], [])
        self.assertEqual(rows[0]["alerts"], [])
        self.assertEqual(len(model.recent_for_user(self.user_id, limit=1)), 1)

        db = Database()
        try:
            db.execute(
                "UPDATE conflict_overrides SET medicines = %s, alerts = %s WHERE id = %s",
                ("not-json", "not-json", first_id),
            )
            rows = model.recent_for_user(self.user_id)
            self.assertEqual(rows[1]["medicines"], [])
            self.assertEqual(rows[1]["alerts"], [])
        finally:
            db.execute(
                "DELETE FROM conflict_overrides WHERE user_id = %s", (self.user_id,)
            )
            db.close()


class EmergencyContactModelMySQLTests(MySQLIntegrationTestCase):
    def test_grouped_orders_categories_and_items(self):
        model = EmergencyContactModel()
        self.assertEqual(model.table, "emergency_contacts")
        category = f"Integration Category {uuid.uuid4().hex}"
        db = Database()
        try:
            db.execute(
                "INSERT INTO emergency_contacts "
                "(category, title, description, phone, category_order, item_order) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (category, "Second Line", "Second description", "1002", 99999, 2),
            )
            db.execute(
                "INSERT INTO emergency_contacts "
                "(category, title, description, phone, category_order, item_order) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (category, "First Line", "First description", "1001", 99999, 1),
            )
            groups = model.grouped()
        finally:
            db.execute(
                "DELETE FROM emergency_contacts WHERE category = %s", (category,)
            )
            db.close()

        matching = [group for group in groups if group["category"] == category]
        self.assertEqual(len(matching), 1)
        self.assertEqual(
            matching[0]["items"],
            [
                {"title": "First Line", "desc": "First description", "phone": "1001"},
                {"title": "Second Line", "desc": "Second description", "phone": "1002"},
            ],
        )
        self.assertEqual(groups[-1]["category"], category)


class UserModelMySQLTests(MySQLIntegrationTestCase):
    def setUp(self):
        super().setUp()
        self.created_emails = []

    def tearDown(self):
        db = Database()
        try:
            for email in self.created_emails:
                db.execute(
                    "DELETE patient_health_profiles FROM patient_health_profiles "
                    "JOIN users ON users.id = patient_health_profiles.user_id "
                    "WHERE users.email = %s",
                    (email,),
                )
                db.execute("DELETE FROM patients WHERE email = %s", (email,))
                db.execute("DELETE FROM users WHERE email = %s", (email,))
        finally:
            db.close()
        super().tearDown()

    def _email(self, prefix="user"):
        email = f"{prefix}-{uuid.uuid4().hex}@example.test"
        self.created_emails.append(email)
        return email

    def test_password_helpers_table_save_and_from_db(self):
        blank = UserModel(email=self._email())
        self.assertEqual(blank.table, "users")
        self.assertFalse(blank.check_password("anything"))

        user = UserModel(name="Asha Test", email=self._email(), password="Secret123!")
        self.assertTrue(user.check_password("Secret123!"))
        self.assertFalse(user.check_password("wrong"))

        saved_id = user.save()
        db = Database()
        try:
            row = db.fetch_one("SELECT * FROM users WHERE id = %s", (saved_id,))
            patient = db.fetch_one(
                "SELECT patient_code, full_name FROM patients WHERE user_id = %s",
                (saved_id,),
            )
        finally:
            db.close()
        self.assertEqual(row["email_verified"], 1)
        self.assertEqual(patient["full_name"], "Asha Test")
        self.assertEqual(patient["patient_code"], f"ML-{saved_id:05d}")

        loaded = UserModel.from_db(row)
        self.assertEqual(loaded.name, "Asha Test")
        self.assertEqual(loaded.email, user.email)
        self.assertEqual(loaded.role, "user")
        self.assertTrue(loaded.check_password("Secret123!"))
        self.assertEqual(loaded.allergies, "")
        self.assertIsNone(loaded.profile_photo)
        self.assertIsNone(UserModel.from_db(None))
        self.assertIn("Asha Test", str(loaded))
        self.assertIn(user.email, repr(loaded))

    def test_updates_account_email_and_password_helpers(self):
        user = UserModel(name="Before", email=self._email(), password="Secret123!")
        saved_id = user.save()

        user.name = "After Update"
        user.update(saved_id)
        db = Database()
        try:
            row = db.fetch_one("SELECT name, password FROM users WHERE id = %s", (saved_id,))
        finally:
            db.close()
        self.assertEqual(row["name"], "After Update")
        self.assertTrue(UserModel.from_db({**row, "email": user.email, "role": "user"}).check_password("Secret123!"))

        user.set_password("NewPass456!")
        user.update(saved_id, update_password=True)
        db = Database()
        try:
            row = db.fetch_one("SELECT password FROM users WHERE id = %s", (saved_id,))
        finally:
            db.close()
        self.assertTrue(check_password_hash(row["password"], "NewPass456!"))

        user.phone = "9800000000"
        user.address = "Kathmandu"
        user.date_of_birth = "1990-01-01"
        user.allergies = "Penicillin"
        user.update_profile(saved_id)
        user.set_password("ProfilePass789!")
        user.update_profile(saved_id, update_password=True)
        db = Database()
        try:
            row = db.fetch_one(
                "SELECT phone, address, allergies, password FROM users WHERE id = %s",
                (saved_id,),
            )
            profile = db.fetch_one(
                "SELECT allergies FROM patient_health_profiles WHERE user_id = %s",
                (saved_id,),
            )
        finally:
            db.close()
        self.assertEqual(row["phone"], "9800000000")
        self.assertEqual(row["address"], "Kathmandu")
        self.assertEqual(row["allergies"], "Penicillin")
        self.assertTrue(check_password_hash(row["password"], "ProfilePass789!"))
        self.assertEqual(profile["allergies"], "Penicillin")

        user.update_password(saved_id, "AliasPass123!")
        db = Database()
        try:
            row = db.fetch_one("SELECT password FROM users WHERE id = %s", (saved_id,))
        finally:
            db.close()
        self.assertTrue(check_password_hash(row["password"], "AliasPass123!"))

        new_email = self._email("account")
        user.update_account(saved_id, "Account Name", new_email)
        user.email = new_email
        db = Database()
        try:
            row = db.fetch_one(
                "SELECT name, email FROM users WHERE id = %s", (saved_id,)
            )
        finally:
            db.close()
        self.assertEqual(row["name"], "Account Name")
        self.assertEqual(row["email"], new_email)

        self.assertTrue(user.email_exists())
        self.assertFalse(user.email_exists(exclude_id=saved_id))
        self.assertTrue(user.email_exists(exclude_id=self.user_id))
        user.email = self._email("missing")
        self.assertFalse(user.email_exists())

    def test_delete_unverified_account_removes_user_and_patient(self):
        pending = UserModel(
            name="Pending User",
            email=self._email("pending"),
            password="Secret123!",
            email_verified=False,
        )
        saved_id = pending.save()
        db = Database()
        try:
            row = db.fetch_one(
                "SELECT email_verified FROM users WHERE id = %s", (saved_id,)
            )
            self.assertEqual(row["email_verified"], 0)
        finally:
            db.close()

        pending.delete_unverified_account(saved_id)
        db = Database()
        try:
            user_count = db.fetch_one(
                "SELECT COUNT(*) AS total FROM users WHERE id = %s", (saved_id,)
            )["total"]
            patient_count = db.fetch_one(
                "SELECT COUNT(*) AS total FROM patients WHERE user_id = %s",
                (saved_id,),
            )["total"]
        finally:
            db.close()
        self.assertEqual(user_count, 0)
        self.assertEqual(patient_count, 0)


class DoctorModelMySQLTests(MySQLIntegrationTestCase):
    def setUp(self):
        super().setUp()
        self.doctor_ids = []
        self.patient_ids = []
        db = Database()
        try:
            hospital = db.fetch_one("SELECT id, name FROM hospitals ORDER BY id LIMIT 1")
        finally:
            db.close()
        if not hospital:
            raise unittest.SkipTest("No hospital rows exist; run setup_db.py first")
        self.hospital_id = int(hospital["id"])
        self.hospital_name = hospital["name"]

    def tearDown(self):
        db = Database()
        try:
            for doctor_id in self.doctor_ids:
                db.execute("DELETE FROM doctors WHERE id = %s", (doctor_id,))
            for patient_id in self.patient_ids:
                db.execute("DELETE FROM appointments WHERE patient_id = %s", (patient_id,))
                db.execute("DELETE FROM patients WHERE id = %s", (patient_id,))
        finally:
            db.close()
        super().tearDown()

    def _base_doctor_data(self):
        return {
            "hospital_id": str(self.hospital_id),
            "full_name": f"Dr Integration {uuid.uuid4().hex[:10]}",
            "specialty": "Integrative Medicine",
            "qualification": "MBBS",
            "experience_years": "12",
            "opd_fee_usd": "50",
            "opd_fee_npr": "1500",
            "available": "yes",
        }

    def _create_doctor(self):
        data = self._base_doctor_data()
        key, error = DoctorModel().admin_save_doctor("", data)
        self.assertIsNone(error)
        self.assertTrue(key.startswith("doctor-"))
        doctor_id = int(key.split("-")[1])
        self.doctor_ids.append(doctor_id)
        return doctor_id, key, data["full_name"]

    def test_admin_parse_validation_save_lookup_and_delete(self):
        model = DoctorModel()
        self.assertEqual(model.table, "doctors")
        self.assertEqual(DoctorModel._parse_doctor_id(12), 12)
        self.assertEqual(DoctorModel._parse_doctor_id("doctor-12"), 12)
        self.assertEqual(DoctorModel._parse_doctor_id("12"), 12)
        self.assertIsNone(DoctorModel._parse_doctor_id("bogus"))
        self.assertIsNone(DoctorModel._parse_doctor_id("doctor-abc"))
        self.assertEqual(DoctorModel._admin_int("", "Age", default=3), (3, None))
        self.assertEqual(DoctorModel._admin_int("42", "Age"), (42, None))
        self.assertEqual(
            DoctorModel._admin_int("abc", "Age")[1], "Age must be a whole number."
        )
        self.assertEqual(
            DoctorModel._admin_int("-1", "Age")[1],
            "Age must be between 0 and 100000.",
        )
        self.assertEqual(
            DoctorModel._admin_int("101", "Age", high=100)[1],
            "Age must be between 0 and 100.",
        )

        base = self._base_doctor_data()
        invalid_cases = [
            ("bogus", base, "Invalid doctor record."),
            ("", {**base, "hospital_id": "abc"}, "Choose a hospital for this doctor."),
            (
                "",
                {**base, "hospital_id": "999999999"},
                "Choose an existing hospital for this doctor.",
            ),
            ("", {**base, "full_name": ""}, "Doctor name is required."),
            (
                "",
                {**base, "full_name": "x" * 141},
                "Doctor name must be 140 characters or fewer.",
            ),
            ("", {**base, "specialty": ""}, "Specialty is required."),
            (
                "",
                {**base, "specialty": "x" * 161},
                "Specialty must be 160 characters or fewer.",
            ),
            (
                "",
                {**base, "short_name": "x" * 121},
                "Short name must be 120 characters or fewer.",
            ),
            (
                "",
                {**base, "qualification": "x" * 161},
                "Qualification must be 160 characters or fewer.",
            ),
            (
                "",
                {**base, "clinic_hours": "x" * 121},
                "Clinic hours must be 120 characters or fewer.",
            ),
            ("", {**base, "bio": "x" * 4001}, "Bio must be 4000 characters or fewer."),
            (
                "",
                {**base, "experience_years": "abc"},
                "Experience must be a whole number.",
            ),
            (
                "",
                {**base, "opd_fee_usd": "abc"},
                "OPD fee (USD) must be a whole number.",
            ),
            (
                "",
                {**base, "opd_fee_npr": "abc"},
                "OPD fee (NPR) must be a whole number.",
            ),
            ("doctor-999999999", base, "Doctor not found."),
        ]
        for index, (key, data, message) in enumerate(invalid_cases):
            with self.subTest(index=index, message=message):
                self.assertEqual(model.admin_save_doctor(key, data), (None, message))

        doctor_id, key, full_name = self._create_doctor()
        stored = DoctorModel().admin_get(key)
        self.assertEqual(stored["full_name"], full_name)
        self.assertEqual(stored["record_key"], key)
        self.assertEqual(
            DoctorModel().admin_get(doctor_id)["record_key"], f"doctor-{doctor_id}"
        )
        self.assertIsNone(DoctorModel().admin_get("bogus"))
        self.assertIsNone(DoctorModel().admin_get("doctor-999999999"))

        update_data = {
            **self._base_doctor_data(),
            "full_name": f"{full_name} Updated",
            "bio": "",
            "opd_fee_usd": "70",
            "opd_fee_npr": "2000",
            "available": "on",
        }
        updated_key, error = DoctorModel().admin_save_doctor(key, update_data)
        self.assertIsNone(error)
        self.assertEqual(updated_key, key)
        stored = DoctorModel().admin_get(key)
        self.assertEqual(stored["full_name"], update_data["full_name"])
        self.assertEqual(stored["bio"], f"{full_name} is a integrative medicine specialist practising at {self.hospital_name}.")
        self.assertEqual(stored["followup_fee_usd"], 42)
        self.assertEqual(stored["followup_fee_npr"], 1200)
        self.assertEqual(int(stored["available"]), 1)

        self.assertEqual(model.admin_delete_doctor("bogus"), "Invalid doctor record.")
        self.assertEqual(
            model.admin_delete_doctor("doctor-999999999"), "Doctor not found."
        )
        self.assertIsNone(model.admin_delete_doctor(key))
        self.assertIsNone(DoctorModel().admin_get(key))
        self.doctor_ids.remove(doctor_id)

    def test_search_profile_reviews_booking_and_admin_reviews(self):
        model = DoctorModel()
        doctor_id, key, full_name = self._create_doctor()

        db = Database()
        try:
            db.execute(
                "INSERT INTO doctor_specialties (doctor_id, tag_name) VALUES (%s, %s)",
                (doctor_id, "IntegrationTag"),
            )
            db.execute(
                "INSERT INTO doctor_education (doctor_id, icon_name, credential_text) "
                "VALUES (%s, %s, %s)",
                (doctor_id, "graduation-cap", "MBBS, MD"),
            )
            db.execute(
                "INSERT INTO doctor_insurances (doctor_id, insurance_name) VALUES (%s, %s)",
                (doctor_id, "Integration Insurance"),
            )
        finally:
            db.close()

        keyword_results = model.search(keyword=full_name)
        self.assertEqual([int(row["id"]) for row in keyword_results], [doctor_id])
        self.assertIsInstance(keyword_results[0]["rating"], float)
        self.assertIn(doctor_id, [int(row["id"]) for row in model.search(specialty="Integrative")])
        both = model.search(keyword=full_name, specialty="Integrative")
        self.assertEqual(len(both), 1)
        self.assertEqual(len(model.search(keyword="zzz-no-such-doctor")), 0)
        self.assertIn("Integrative Medicine", model.specialties())
        self.assertGreaterEqual(len(model.list_summaries()), 1)
        self.assertIsNone(model.get_profile(999999999))

        empty_profile = model.get_profile(doctor_id)
        self.assertEqual(empty_profile["doctor"]["full_name"], full_name)
        self.assertEqual(empty_profile["specialties"], ["IntegrationTag"])
        self.assertEqual(empty_profile["education"][0]["credential_text"], "MBBS, MD")
        self.assertEqual(empty_profile["insurances"], ["Integration Insurance"])
        self.assertEqual(empty_profile["reviews"], [])
        self.assertEqual(empty_profile["dates"], [])

        slot_day = (date.today() + timedelta(days=5)).isoformat()
        past_day = (date.today() - timedelta(days=2)).isoformat()
        db = Database()
        try:
            available_slot = db.execute(
                "INSERT INTO doctor_slots (doctor_id, slot_month, slot_day, "
                "slot_month_short, slot_date, slot_time, slot_status, consultation_type) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (doctor_id, "Jan", "05", "Jan", slot_day, "10:00 AM", "available", "In-person OPD"),
            )
            early_slot = db.execute(
                "INSERT INTO doctor_slots (doctor_id, slot_month, slot_day, "
                "slot_month_short, slot_date, slot_time, slot_status, consultation_type) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (doctor_id, "Jan", "05", "Jan", slot_day, "09:00 AM", "reserved", "Video Consult"),
            )
            booked_slot = db.execute(
                "INSERT INTO doctor_slots (doctor_id, slot_month, slot_day, "
                "slot_month_short, slot_date, slot_time, slot_status, consultation_type) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (doctor_id, "Jan", "06", "Jan", slot_day, "11:00 AM", "booked", "In-person OPD"),
            )
            unavailable_slot = db.execute(
                "INSERT INTO doctor_slots (doctor_id, slot_month, slot_day, "
                "slot_month_short, slot_date, slot_time, slot_status, consultation_type) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (doctor_id, "Jan", "06", "Jan", slot_day, "12:00 PM", "unavailable", "In-person OPD"),
            )
            past_slot = db.execute(
                "INSERT INTO doctor_slots (doctor_id, slot_month, slot_day, "
                "slot_month_short, slot_date, slot_time, slot_status, consultation_type) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (doctor_id, "Jan", "01", "Jan", past_day, "09:00 AM", "available", "In-person OPD"),
            )
            patient_id = db.execute(
                "INSERT INTO patients (user_id, patient_code, full_name, email) "
                "VALUES (%s, %s, %s, %s)",
                (
                    self.user_id,
                    f"ML-INT-{uuid.uuid4().hex[:10]}",
                    "Integration Patient",
                    "patient@example.test",
                ),
            )
            self.patient_ids.append(patient_id)
        finally:
            db.close()

        profile_with_slots = model.get_profile(doctor_id)
        self.assertEqual(len(profile_with_slots["dates"]), 1)
        day = profile_with_slots["dates"][0]
        self.assertEqual(day["slot_date"], slot_day)
        self.assertEqual(
            [slot["slot_time"] for slot in day["slots"]],
            ["09:00 AM", "10:00 AM", "11:00 AM", "12:00 PM"],
        )
        self.assertEqual(day["slots"][0]["status"], "available")
        self.assertEqual(day["slots"][0]["consultation_type"], "Video Consult")

        self.assertEqual(
            model.add_review(999999999, self.user_id, "Patient", 4, "Missing doctor"),
            (None, "doctor_not_found"),
        )
        review, error = model.add_review(
            doctor_id, self.user_id, "Integration Patient", 4, "Helpful"
        )
        self.assertIsNone(error)
        self.assertEqual(review["rating"], 4)
        self.assertTrue(review["is_own"])
        self.assertEqual(review["rating_average"], 4.0)
        self.assertEqual(review["review_count"], 1)
        review_id = review["id"]
        self.assertEqual(
            model.add_review(doctor_id, self.user_id, "Integration Patient", 5, "Again"),
            (None, "duplicate_review"),
        )

        updated, error = model.update_review(
            doctor_id, review_id, self.user_id, 5, "Very helpful"
        )
        self.assertIsNone(error)
        self.assertEqual(updated["rating"], 5)
        self.assertEqual(updated["comment"], "Very helpful")
        self.assertEqual(updated["rating_average"], 5.0)
        self.assertEqual(
            model.update_review(doctor_id, 999999999, self.user_id, 4, "Missing"),
            (None, "review_not_found"),
        )
        other_user = self.user_id + 999999
        self.assertEqual(
            model.update_review(doctor_id, review_id, other_user, 1, "Not mine"),
            (None, "not_owner"),
        )
        self.assertEqual(
            model.delete_review(doctor_id, 999999999, self.user_id),
            (None, "review_not_found"),
        )
        self.assertEqual(
            model.delete_review(doctor_id, review_id, other_user),
            (None, "not_owner"),
        )

        own_profile = model.get_profile(doctor_id, user_id=self.user_id)
        self.assertEqual(own_profile["reviews"][0]["comment"], "Very helpful")
        self.assertTrue(own_profile["reviews"][0]["is_own"])
        self.assertEqual(own_profile["doctor"]["review_count"], 1)
        other_profile = model.get_profile(doctor_id, user_id=other_user)
        self.assertFalse(other_profile["reviews"][0]["is_own"])

        admin_rows = model.admin_reviews()
        admin_row = next(row for row in admin_rows if int(row["id"]) == int(review_id))
        self.assertEqual(admin_row["doctor_name"], full_name)
        self.assertEqual(admin_row["hospital_name"], self.hospital_name)
        self.assertEqual(model.admin_delete_review(999999999), (False, "Review not found."))
        self.assertEqual(model.admin_delete_review(review_id), (True, None))
        self.assertEqual(model.get_profile(doctor_id)["reviews"], [])

        second_review, error = model.add_review(
            doctor_id, self.user_id, "Integration Patient", 3, "Will delete"
        )
        self.assertIsNone(error)
        deleted, error = model.delete_review(doctor_id, second_review["id"], self.user_id)
        self.assertIsNone(error)
        self.assertEqual(deleted["deleted_id"], second_review["id"])
        self.assertEqual(deleted["review_count"], 0)
        self.assertEqual(deleted["rating_average"], 0.0)

        patient = model.get_patient(self.user_id)
        self.assertEqual(int(patient["id"]), patient_id)
        self.assertEqual(
            model.book_appointment(patient_id, doctor_id, 999999999, "In-person OPD"),
            (None, "That time slot is not available for this doctor."),
        )
        self.assertEqual(
            model.book_appointment(patient_id, doctor_id, booked_slot, "In-person OPD"),
            (None, "This time slot has already been booked."),
        )
        self.assertEqual(
            model.book_appointment(patient_id, doctor_id, unavailable_slot, "In-person OPD"),
            (None, "This time slot is unavailable."),
        )
        self.assertEqual(
            model.book_appointment(patient_id, doctor_id, past_slot, "In-person OPD"),
            (None, "That time slot is in the past."),
        )

        appointment, error = model.book_appointment(
            patient_id, doctor_id, available_slot, "Video Consult"
        )
        self.assertIsNone(error)
        self.assertEqual(appointment["doctor_name"], full_name)
        self.assertEqual(appointment["status"], "Demo Reserved")
        self.assertEqual(appointment["consultation_type"], "In-person OPD")
        self.assertEqual(appointment["fee_label"], "$50 / Rs. 1,500")
        self.assertEqual(
            model.book_appointment(patient_id, doctor_id, available_slot, "In-person OPD"),
            (None, "This time slot has already been booked."),
        )

        appointments = model.appointments_for(self.user_id)
        self.assertEqual(len(appointments), 1)
        self.assertEqual(int(appointments[0]["id"]), appointment["id"])
        self.assertEqual(appointments[0]["doctor_name"], full_name)
        self.assertEqual(appointments[0]["hospital_name"], self.hospital_name)

        db = Database()
        try:
            db.execute("UPDATE doctors SET available = 0 WHERE id = %s", (doctor_id,))
            closed_slot = db.execute(
                "INSERT INTO doctor_slots (doctor_id, slot_month, slot_day, "
                "slot_month_short, slot_date, slot_time, slot_status, consultation_type) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (doctor_id, "Jan", "07", "Jan", slot_day, "09:00 AM", "available", "In-person OPD"),
            )
        finally:
            db.close()
        self.assertEqual(
            model.book_appointment(patient_id, doctor_id, closed_slot, "In-person OPD"),
            (None, "This doctor is not currently accepting demo reservations."),
        )
        self.assertEqual(model.get_patient(other_user), None)


class AuthSecurityModelMySQLTests(MySQLIntegrationTestCase):
    def test_password_reset_and_mfa_code_helpers(self):
        from app.models.auth_security_model import AuthSecurityModel, utc_now

        model = AuthSecurityModel()
        self.assertEqual(model.table, "password_reset_tokens")
        now = utc_now()
        expires = now + timedelta(minutes=10)
        try:
            model.invalidate_password_reset_tokens(self.user_id, now=now)
            model.invalidate_mfa_codes(self.user_id, now=now)

            first_id = model.create_mfa_code(
                self.user_id, "a" * 64, expires, now=now
            )
            latest = model.find_latest_mfa_code(self.user_id)
            self.assertEqual(int(latest["id"]), first_id)
            self.assertEqual(latest["code_hash"], "a" * 64)
            self.assertEqual(int(latest["attempts"]), 0)

            second_id = model.create_mfa_code(
                self.user_id, "b" * 64, expires, now=now
            )
            latest = model.find_latest_mfa_code(self.user_id)
            self.assertEqual(int(latest["id"]), second_id)
            model.increment_mfa_code_attempts(second_id)
            self.assertEqual(
                int(model.find_latest_mfa_code(self.user_id)["attempts"]), 1
            )

            model.invalidate_mfa_codes(self.user_id, now=now)
            self.assertIsNone(model.find_latest_mfa_code(self.user_id))
        finally:
            db = Database()
            try:
                db.execute(
                    "DELETE FROM mfa_codes WHERE user_id = %s", (self.user_id,)
                )
            finally:
                db.close()


class CalendarModelMySQLTests(MySQLIntegrationTestCase):
    def test_create_and_update_events(self):
        from app.models.calendar_model import CalendarModel

        model = CalendarModel()
        self.assertEqual(model.table, "calendar_events")
        data = {
            "type": "appointment",
            "title": "Integration Visit",
            "category": "Checkup",
            "date": "2026-12-30",
            "start": "09:30",
            "end": "",
            "provider": "Dr Integration",
            "location": "City Hospital",
            "reminder": "1 day before",
            "notes": "Bring reports",
            "status": "Upcoming",
        }
        try:
            created = model.create_event(self.user_id, data)
            self.assertEqual(created["title"], "Integration Visit")
            self.assertIsNone(created["end_time"])
            event_id = int(created["id"])

            updated = model.update_event(
                event_id,
                self.user_id,
                {**data, "title": "Integration Visit Updated", "end": "10:30"},
            )
            self.assertEqual(updated["title"], "Integration Visit Updated")
            self.assertEqual(updated["end_time"], "10:30")
            self.assertIsNone(model.update_event(999999999, self.user_id, data))
        finally:
            db = Database()
            try:
                db.execute(
                    "DELETE FROM calendar_events WHERE user_id = %s", (self.user_id,)
                )
            finally:
                db.close()


class FacilityModelMySQLTests(MySQLIntegrationTestCase):
    def test_admin_get_facility_for_hospital_and_trauma(self):
        from app.models.facility_model import FacilityModel

        model = FacilityModel()
        self.assertEqual(model.table, "hospitals")
        self.assertIsNone(model.admin_get_facility("bogus"))
        self.assertIsNone(model.admin_get_facility("hospital-999999999"))
        self.assertIsNone(model.admin_get_facility("trauma-999999999"))

        db = Database()
        trauma_id = None
        try:
            hospital = db.fetch_one(
                "SELECT id, name, facility_type FROM hospitals ORDER BY id LIMIT 1"
            )
            self.assertIsNotNone(hospital)
            facility_type = (hospital.get("facility_type") or "hospital").lower()
            if facility_type not in ("hospital", "pharmacy"):
                facility_type = "hospital"
            hospital_view = model.admin_get_facility(f"hospital-{hospital['id']}")
            self.assertEqual(hospital_view["kind"], "facility")
            self.assertEqual(hospital_view["name"], hospital["name"])
            self.assertEqual(
                hospital_view["record_key"], f"{facility_type}-{hospital['id']}"
            )

            trauma_id = db.execute(
                "INSERT INTO trauma_centers "
                "(name, address, latitude, longitude, phone, trauma_level, "
                "trauma_capability, emergency_available) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, 1)",
                (
                    f"Integration Trauma {uuid.uuid4().hex[:8]}",
                    "Integration Road",
                    27.7,
                    85.3,
                    "01-555-0000",
                    "Level I",
                    "verified",
                ),
            )
            trauma_view = model.admin_get_facility(f"trauma-{trauma_id}")
            self.assertEqual(trauma_view["kind"], "trauma")
            self.assertEqual(trauma_view["facility_type"], "trauma")
            self.assertTrue(trauma_view["emergency_available"])
            self.assertEqual(trauma_view["record_key"], f"trauma-{trauma_id}")
        finally:
            if trauma_id is not None:
                db.execute("DELETE FROM trauma_centers WHERE id = %s", (trauma_id,))
            db.close()


if __name__ == "__main__":
    unittest.main()
