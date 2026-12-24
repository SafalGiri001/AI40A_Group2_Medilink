import unittest

from app.models.schema import (
    _copy_flat_prescriptions,
    _prepare_prescription_tables,
)
from app.models.database import PRESCRIPTION_TABLES_SQL


class _FakePrescriptionDB:
    def __init__(self, tables=(), columns=None, legacy_rows=None, medicine_counts=None):
        self.tables = set(tables)
        self.columns = columns or {}
        self.legacy_rows = list(legacy_rows or [])
        self.medicine_counts = list(medicine_counts or [])
        self.executed = []
        self._next_prescription_id = 100

    def fetch_one(self, query, params=()):
        if "information_schema.TABLES" in query:
            return {"total": 1 if params and params[0] in self.tables else 0}
        if "information_schema.COLUMNS" in query:
            table, column = params
            return {"total": 1 if column in self.columns.get(table, set()) else 0}
        if "COUNT(*) AS total FROM prescription_medicines" in query:
            return {"total": self.medicine_counts.pop(0)}
        raise AssertionError(f"Unexpected fetch_one: {query} {params}")

    def fetch_all(self, query, params=()):
        if "FROM information_schema.TABLE_CONSTRAINTS" in query:
            return [{"name": "fk_legacy_user"}]
        if "FROM prescriptions ORDER BY id" in query:
            return list(self.legacy_rows)
        raise AssertionError(f"Unexpected fetch_all: {query} {params}")

    def execute(self, query, params=()):
        self.executed.append((query, params))
        if query.startswith("INSERT INTO prescriptions "):
            self._next_prescription_id += 1
            return self._next_prescription_id
        return None


def _legacy_row(medicine, status="active", prescribed_by="Dr. A", prescribed_date="2026-01-01", created_at="2026-01-01 10:00:00"):
    return {
        "user_id": 7,
        "medicine_name": medicine,
        "dosage": "500 mg",
        "frequency": "1-0-1",
        "instructions": "After food",
        "prescribed_by": prescribed_by,
        "prescribed_date": prescribed_date,
        "status": status,
        "created_at": created_at,
    }


class PreparePrescriptionTablesTests(unittest.TestCase):
    def test_rejects_leftover_legacy_table(self):
        db = _FakePrescriptionDB(tables={"prescriptions_flat_legacy"})
        with self.assertRaises(RuntimeError) as ctx:
            _prepare_prescription_tables(db)
        self.assertIn("prescriptions_flat_legacy", str(ctx.exception))
        self.assertEqual(db.executed, [])

    def test_rejects_unrecognised_existing_table(self):
        db = _FakePrescriptionDB(
            tables={"prescriptions"}, columns={"prescriptions": set()}
        )
        with self.assertRaises(RuntimeError) as ctx:
            _prepare_prescription_tables(db)
        self.assertIn("unrecognised shape", str(ctx.exception))
        self.assertEqual(db.executed, [])

    def test_creates_tables_when_prescriptions_table_is_normalized(self):
        db = _FakePrescriptionDB(
            tables={"prescriptions"},
            columns={"prescriptions": {"doctor_name", "user_id"}},
        )
        _prepare_prescription_tables(db)
        executed_sql = [sql for sql, _ in db.executed]
        self.assertEqual(executed_sql, list(PRESCRIPTION_TABLES_SQL))
        self.assertFalse(any("RENAME TABLE" in sql for sql in executed_sql))

    def test_migrates_flat_table_and_copies_rows(self):
        rows = [
            _legacy_row("Paracetamol", status="active"),
            _legacy_row("Ibuprofen", status="inactive"),
            _legacy_row("Cetirizine", status="inactive", prescribed_date="2026-02-02"),
        ]
        db = _FakePrescriptionDB(
            tables={"prescriptions"},
            columns={"prescriptions": {"medicine_name", "user_id"}},
            legacy_rows=rows,
            medicine_counts=[0, 3],
        )
        _prepare_prescription_tables(db)
        executed_sql = [sql for sql, _ in db.executed]
        self.assertTrue(any("RENAME TABLE prescriptions TO prescriptions_flat_legacy" in sql for sql in executed_sql))
        self.assertTrue(any("DROP FOREIGN KEY `fk_legacy_user`" in sql for sql in executed_sql))
        prescription_inserts = [
            (sql, params) for sql, params in db.executed if sql.startswith("INSERT INTO prescriptions ")
        ]
        medicine_inserts = [
            (sql, params) for sql, params in db.executed if sql.startswith("INSERT INTO prescription_medicines ")
        ]
        self.assertEqual(len(prescription_inserts), 2)
        self.assertEqual(prescription_inserts[0][1][4], "active")
        self.assertEqual(prescription_inserts[1][1][4], "inactive")
        self.assertEqual(len(medicine_inserts), 3)
        self.assertEqual(executed_sql[-1], "DROP TABLE prescriptions_flat_legacy")

    def test_copy_flat_prescriptions_raises_on_count_mismatch(self):
        db = _FakePrescriptionDB(
            medicine_counts=[0, 1],
        )
        with self.assertRaises(RuntimeError) as ctx:
            _copy_flat_prescriptions(
                db, [_legacy_row("Paracetamol"), _legacy_row("Ibuprofen")]
            )
        self.assertIn("Copied 1 of 2 medicines", str(ctx.exception))

    def test_copy_flat_prescriptions_groups_blank_prescriber_and_status(self):
        rows = [
            _legacy_row("Paracetamol", status="inactive", prescribed_by=None),
            _legacy_row("Ibuprofen", status="inactive", prescribed_by=None),
        ]
        db = _FakePrescriptionDB(medicine_counts=[5, 7])
        _copy_flat_prescriptions(db, rows)
        prescription_inserts = [
            params for sql, params in db.executed if sql.startswith("INSERT INTO prescriptions ")
        ]
        self.assertEqual(len(prescription_inserts), 1)
        self.assertEqual(prescription_inserts[0][1], "")
        self.assertEqual(prescription_inserts[0][4], "inactive")
        self.assertEqual(
            [sql for sql, _ in db.executed][-1], "DROP TABLE prescriptions_flat_legacy"
        )


if __name__ == "__main__":
    unittest.main()
