import unittest
from datetime import date, datetime

from app.models.doctor_model import _display_date, _iso_datetime


class DoctorSerializationHelperTests(unittest.TestCase):
    def test_iso_datetime_formats_and_passes_through(self):
        self.assertIsNone(_iso_datetime(None))
        self.assertEqual(
            _iso_datetime(datetime(2026, 12, 24, 9, 30, 15)),
            "2026-12-24 09:30:15",
        )
        self.assertEqual(_iso_datetime(date(2026, 12, 24)), "2026-12-24")
        self.assertEqual(_iso_datetime("2026-12-24"), "2026-12-24")

    def test_display_date_formats_and_falls_back(self):
        self.assertEqual(_display_date(None), "")
        self.assertEqual(_display_date(datetime(2026, 12, 24, 9, 30)), "24 Dec 2026")
        self.assertEqual(_display_date(date(2026, 12, 24)), "24 Dec 2026")
        self.assertEqual(_display_date("2026-12-24 09:30:00"), "24 Dec 2026")
        self.assertEqual(_display_date("not a date"), "not a date")


if __name__ == "__main__":
    unittest.main()
