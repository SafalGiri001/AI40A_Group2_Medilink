import unittest
import uuid
from datetime import date
from unittest.mock import patch

from flask import Flask, g

import config
from app.models import Database, PrescriptionModel, VaultModel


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
    REQUIRED_TABLES = ("users", "vault_records", "prescriptions", "prescription_medicines")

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

            Database.close_request_connection()
            self.assertNotIn("database_connection", g)
            self.assertFalse(connection.open)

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
            self.assertIsNone(Database._check_schema_conflict(db))
            Database.ensure_trauma_centers_schema(db)
            Database._ensure_columns(db, "users", {"email": "VARCHAR(100) NOT NULL"})
            Database._ensure_unique_key(db, "users", "email", "email")
            self.assertTrue(Database._table_exists(db, "vault_records"))
            self.assertTrue(Database._column_exists(db, "vault_records", "file_data"))
            Database._ensure_foreign_key(
                db,
                "doctor_reviews",
                "fk_reviews_user",
                "FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE",
            )
        finally:
            db.close()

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
        finally:
            db.close()

    def test_json_list_normalises_legacy_cells(self):
        self.assertEqual(Database._json_list(None), [])
        self.assertEqual(Database._json_list(""), [])
        self.assertEqual(Database._json_list([1, 2]), [1, 2])
        self.assertEqual(Database._json_list('["a", "b"]'), ["a", "b"])
        self.assertEqual(Database._json_list(b'["x"]'), ["x"])
        self.assertEqual(Database._json_list("not json"), [])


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


if __name__ == "__main__":
    unittest.main()
