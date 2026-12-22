import unittest
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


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
