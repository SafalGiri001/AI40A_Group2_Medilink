import unittest
from unittest.mock import patch

import config
from app.models.base_model import VALID_NAME, check_name
from app.models.database import (
    Database,
    _check_schema_conflict,
    _ensure_foreign_key,
    _ensure_unique_key,
    _ssl_options,
)


class _QueueDB:
    def __init__(self, fetch_one_results=None, fetch_all_results=None):
        self.fetch_one_results = list(fetch_one_results or [])
        self.fetch_all_results = list(fetch_all_results or [])
        self.executed = []
        self.closed = False

    def fetch_one(self, query, params=()):
        return self.fetch_one_results.pop(0)

    def fetch_all(self, query, params=()):
        return self.fetch_all_results.pop(0)

    def execute(self, query, params=()):
        self.executed.append((query, params))
        return 1

    def close(self):
        self.closed = True


class SslOptionsUnitTests(unittest.TestCase):
    def test_returns_none_when_no_tls_is_configured(self):
        with patch.object(config, "MYSQL_SSL_CA", None), patch.object(
            config, "MYSQL_SSL_CERT", None
        ), patch.object(config, "MYSQL_SSL_KEY", None):
            self.assertIsNone(_ssl_options())

    def test_builds_options_from_ca_cert_and_key(self):
        with patch.object(config, "MYSQL_SSL_CA", "/certs/ca.pem"), patch.object(
            config, "MYSQL_SSL_CERT", "/certs/client-cert.pem"
        ), patch.object(config, "MYSQL_SSL_KEY", "/certs/client-key.pem"), patch.object(
            config, "MYSQL_SSL_VERIFY", True
        ):
            self.assertEqual(
                _ssl_options(),
                {
                    "check_hostname": True,
                    "verify_mode": True,
                    "ca": "/certs/ca.pem",
                    "cert": "/certs/client-cert.pem",
                    "key": "/certs/client-key.pem",
                },
            )

    def test_ca_only_configuration_omits_cert_and_key(self):
        with patch.object(config, "MYSQL_SSL_CA", "/certs/ca.pem"), patch.object(
            config, "MYSQL_SSL_CERT", ""
        ), patch.object(config, "MYSQL_SSL_KEY", ""), patch.object(
            config, "MYSQL_SSL_VERIFY", False
        ):
            options = _ssl_options()
        self.assertEqual(
            options, {"check_hostname": False, "verify_mode": False, "ca": "/certs/ca.pem"}
        )
        self.assertNotIn("cert", options)
        self.assertNotIn("key", options)


class CheckNameUnitTests(unittest.TestCase):
    def test_accepts_simple_column_names(self):
        self.assertTrue(VALID_NAME.fullmatch("email"))
        self.assertTrue(VALID_NAME.fullmatch("created_at"))
        check_name("id")
        check_name("_private1")

    def test_rejects_unsafe_column_names(self):
        for name in ("email; DROP TABLE users", "1column", "col name", ""):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    check_name(name)


class DatabaseHelperUnitTests(unittest.TestCase):
    def test_check_schema_conflict_skips_missing_tables_and_raises_on_mismatch(self):
        db = _QueueDB(
            fetch_one_results=[
                {"total": 0},
                {"total": 1},
                {"total": 0},
            ]
        )
        with self.assertRaises(RuntimeError) as ctx:
            _check_schema_conflict(db)
        self.assertIn("specialties", str(ctx.exception))
        self.assertIn("name", str(ctx.exception))

    def test_check_schema_conflict_passes_when_all_columns_exist(self):
        db = _QueueDB(fetch_one_results=[{"total": 1}, {"total": 1}] * 7)
        self.assertIsNone(_check_schema_conflict(db))

    def test_ensure_unique_key_adds_missing_index(self):
        db = _QueueDB(fetch_one_results=[{"total": 0}])
        _ensure_unique_key(db, "users", "uq_users_email", "email")
        self.assertEqual(len(db.executed), 1)
        sql, params = db.executed[0]
        self.assertIn("ALTER TABLE users ADD UNIQUE KEY uq_users_email (email)", sql)
        self.assertEqual(params, ())

    def test_ensure_unique_key_keeps_existing_index(self):
        db = _QueueDB(fetch_one_results=[{"total": 1}])
        _ensure_unique_key(db, "users", "uq_users_email", "email")
        self.assertEqual(db.executed, [])

    def test_ensure_foreign_key_adds_missing_constraint(self):
        db = _QueueDB(fetch_one_results=[{"total": 0}])
        _ensure_foreign_key(
            db, "doctor_reviews", "fk_reviews_user", "user_id", "users"
        )
        self.assertEqual(len(db.executed), 1)
        sql, params = db.executed[0]
        self.assertIn(
            "ALTER TABLE doctor_reviews ADD CONSTRAINT fk_reviews_user "
            "FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE",
            sql,
        )
        self.assertEqual(params, ())

    def test_ensure_foreign_key_keeps_existing_constraint(self):
        db = _QueueDB(fetch_one_results=[{"total": 1}])
        _ensure_foreign_key(
            db, "doctor_reviews", "fk_reviews_user", "user_id", "users"
        )
        self.assertEqual(db.executed, [])

    def test_ensure_columns_adds_only_missing_columns(self):
        db = _QueueDB(
            fetch_all_results=[[{"Field": "id"}, {"Field": "name"}]],
        )
        Database._ensure_columns(
            db,
            "example_table",
            {"name": "VARCHAR(80)", "city": "VARCHAR(40) DEFAULT NULL"},
        )
        self.assertEqual(len(db.executed), 1)
        sql, _ = db.executed[0]
        self.assertEqual(
            sql, "ALTER TABLE example_table ADD COLUMN city VARCHAR(40) DEFAULT NULL"
        )

    def test_ensure_trauma_schema_returns_early_without_table(self):
        db = _QueueDB(fetch_one_results=[{"total": 0}])
        Database.ensure_trauma_centers_schema(db)
        self.assertEqual(db.executed, [])
        self.assertFalse(db.closed)

    def test_ensure_hospital_columns_returns_early_without_table(self):
        db = _QueueDB(fetch_one_results=[{"total": 0}])
        Database.ensure_hospital_columns(db)
        self.assertEqual(db.executed, [])
        self.assertFalse(db.closed)

    def test_ensure_hospital_columns_adds_columns_when_table_exists(self):
        db = _QueueDB(
            fetch_one_results=[{"total": 1}],
            fetch_all_results=[[{"Field": "id"}]],
        )
        Database.ensure_hospital_columns(db)
        self.assertEqual(len(db.executed), 2)
        self.assertIn("ADD COLUMN specialty", db.executed[0][0])
        self.assertIn("ADD COLUMN photo", db.executed[1][0])


if __name__ == "__main__":
    unittest.main()
