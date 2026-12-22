import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


class _FakeDoctorSeedDB:
    def __init__(self):
        self.calls = []

    def execute(self, query, params=None):
        self.calls.append((query, params))
        return 1

    def fetch_one(self, query, params=None):
        self.calls.append((query, params))
        if query.startswith("SELECT id FROM hospitals"):
            return {"id": 901}
        if query.startswith("SELECT id FROM doctors"):
            return {"id": 7}
        if query.startswith("SELECT id FROM specialties"):
            return {"id": 1}
        if query.startswith("SELECT id FROM doctor_specialties"):
            return {"id": 1}
        if query.startswith("SELECT id FROM doctor_education"):
            return {"id": 1}
        if query.startswith("SELECT id FROM doctor_reviews"):
            return {"id": 1}
        if "COUNT(*) AS total" in query and "FROM doctor_reviews" in query:
            return {"total": 5, "average": 5.0}
        raise AssertionError(f"unexpected query: {query}")

    def fetch_all(self, query, params=None):
        self.calls.append((query, params))
        if "FROM doctor_slots" in query:
            return []
        raise AssertionError(f"unexpected query: {query}")


class SeedReviewConsistencyTests(unittest.TestCase):
    def test_seeded_doctors_have_coherent_review_summaries(self):
        import seed

        for doctor in seed.DOCTORS:
            with self.subTest(doctor=doctor["full_name"]):
                reviews = doctor["reviews"]
                self.assertTrue(reviews)
                average = round(
                    sum(rating for _, rating, _ in reviews) / len(reviews), 1
                )
                self.assertEqual(doctor["review_count"], len(reviews))
                self.assertEqual(doctor["rating"], average)

    def test_seed_update_does_not_overwrite_review_summary(self):
        source = (ROOT / "seed.py").read_text(encoding="utf-8")
        self.assertIn('if column not in ("rating", "review_count")', source)
        self.assertIn("UPDATE doctors SET review_count = %s, rating = %s", source)

    def test_existing_doctor_is_relinked_to_seeded_hospital(self):
        import seed

        doctor = seed.DoctorCatalog._doctor_profile(*seed.DOCTOR_ROWS[0])
        fake_db = _FakeDoctorSeedDB()
        with (
            patch.multiple(
                seed,
                HOSPITAL_RENAMES={},
                DOCTOR_HOSPITAL_NAMES=(doctor["hospital"],),
                DOCTORS=[doctor],
            ),
            patch.object(
                seed.DoctorSlotSchedule,
                "_missing_slot_entries",
                return_value=[],
            ),
            patch.object(
                seed.DoctorCatalog,
                "_doctor_hospital_departments",
                return_value=[],
            ),
        ):
            seed.DatabaseSeeder.seed_doctors(db=fake_db, verbose=False)

        updates = [
            params
            for query, params in fake_db.calls
            if query.startswith("UPDATE doctors SET") and "hospital_id = %s" in query
        ]
        self.assertEqual(len(updates), 1)
        self.assertEqual(updates[0][0], 901)
        self.assertEqual(updates[0][-1], 7)


class SeedHospitalDepartmentTests(unittest.TestCase):
    def test_doctor_hospitals_get_department_rows_without_duplicates(self):
        import seed

        departments = seed._doctor_hospital_departments()
        keys = [
            (row["hospital"], row["name"], row["doctor"]) for row in departments
        ]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(departments)
        for doctor in seed.DOCTORS:
            hospital = doctor["hospital"]
            matching = [
                row
                for row in departments
                if row["hospital"] == hospital and row["doctor"] == doctor["full_name"]
            ]
            self.assertEqual(len(matching), 1)
            row = matching[0]
            self.assertTrue(row["name"].endswith(" Department"))
            self.assertEqual(row["tags"], doctor["qualification"])
            self.assertEqual(row["role"], "Consultant")


class SeedSlotRollingTests(unittest.TestCase):
    def test_missing_slot_entries_fills_each_of_the_next_four_days(self):
        import seed

        today = date(2026, 12, 21)
        missing = seed._missing_slot_entries(today, [])

        self.assertEqual(len(missing), 4 * len(seed.SLOT_TIMES))
        dates = sorted({day.isoformat() for day, _ in missing})
        self.assertEqual(
            dates,
            ["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-25"],
        )

    def test_missing_slot_entries_only_adds_absent_days_or_times(self):
        import seed

        today = date(2026, 12, 21)
        existing = [
            {"slot_date": "2026-12-22", "slot_time": slot_time}
            for slot_time in seed.SLOT_TIMES
        ]
        existing += [
            {
                "slot_date": "2026-12-23",
                "slot_time": time,
            }
            for time in seed.SLOT_TIMES
        ]
        existing.append({"slot_date": "2026-12-24", "slot_time": "09:00 AM"})
        existing.append({"slot_date": "2026-12-21", "slot_time": "09:00 AM"})

        missing = seed._missing_slot_entries(today, existing)

        self.assertEqual(
            {(day.isoformat(), time) for day, time in missing},
            {
                ("2026-12-24", "10:30 AM"),
                ("2026-12-24", "01:30 PM"),
                ("2026-12-24", "03:30 PM"),
                ("2026-12-25", "09:00 AM"),
                ("2026-12-25", "10:30 AM"),
                ("2026-12-25", "01:30 PM"),
                ("2026-12-25", "03:30 PM"),
            },
        )


if __name__ == "__main__":
    unittest.main()
