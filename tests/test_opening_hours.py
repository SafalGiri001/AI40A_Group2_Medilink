import unittest
from datetime import datetime

from app.utils.opening_hours import NEPAL_TZ, is_open_24_hours, is_open_now


NOW = datetime(2026, 12, 17, 14, 0, tzinfo=NEPAL_TZ)


class OpeningHoursTests(unittest.TestCase):
    def test_open_24_hours_and_24_7_are_always_open(self):
        self.assertTrue(is_open_now("Open 24 hours", NOW))
        self.assertTrue(is_open_now("24/7", NOW))
        self.assertTrue(is_open_now("Open 24 hours Mon-Sat; Sun, 7:15 AM - 12:00 AM", NOW))

    def test_daily_range_covers_current_time(self):
        self.assertTrue(is_open_now("Open daily, 6:00 AM - 9:00 PM", NOW))
        self.assertFalse(is_open_now("Open daily, 10:00 AM - 2:00 PM", NOW))
        self.assertTrue(is_open_now("Open daily, 2:00 PM - 6:00 PM", NOW))

    def test_split_ranges_joined_by_ampersand(self):
        morning = datetime(2026, 12, 17, 10, 0, tzinfo=NEPAL_TZ)
        evening = datetime(2026, 12, 17, 17, 0, tzinfo=NEPAL_TZ)
        self.assertTrue(
            is_open_now("Open daily, 7:30 AM - 11:00 AM & 4:00 PM - 8:30 PM", morning)
        )
        self.assertTrue(
            is_open_now("Open daily, 7:30 AM - 11:00 AM & 4:00 PM - 8:30 PM", evening)
        )
        self.assertFalse(
            is_open_now("Open daily, 7:30 AM - 11:00 AM & 4:00 PM - 8:30 PM", NOW)
        )

    def test_day_ranges_and_closed_days(self):
        hours = "Sun & Tue-Fri, 8:00 AM - 6:00 PM; closed Mon & Sat"
        self.assertTrue(is_open_now(hours, NOW))
        monday = datetime(2026, 12, 14, 10, 0, tzinfo=NEPAL_TZ)
        self.assertFalse(is_open_now(hours, monday))

    def test_overnight_range_and_empty_or_unknown_hours(self):
        early_morning = datetime(2026, 12, 17, 2, 0, tzinfo=NEPAL_TZ)
        late_evening = datetime(2026, 12, 17, 21, 0, tzinfo=NEPAL_TZ)
        self.assertTrue(is_open_now("Open daily, 8:00 PM - 8:00 AM", early_morning))
        self.assertTrue(is_open_now("Open daily, 8:00 PM - 8:00 AM", late_evening))
        self.assertFalse(is_open_now("Open daily, 8:00 PM - 8:00 AM", NOW))
        self.assertTrue(is_open_now("Open daily, 8:00 PM - 12:00 AM", late_evening))
        self.assertFalse(is_open_now("", NOW))
        self.assertFalse(is_open_now(None, NOW))
        self.assertFalse(is_open_now("Hours not listed", NOW))

    def test_24_hour_detection_requires_explicit_overnight_wording(self):
        for hours in (
            "Open 24 hours",
            "24/7",
            "Emergency open 24 hours",
            "24-hour emergency service",
            "Open 24 hrs",
            "Round-the-clock care",
        ):
            with self.subTest(hours=hours):
                self.assertTrue(is_open_24_hours(hours))

        for hours in (
            "",
            None,
            "24 beds",
            "Room 24, 9:00 AM - 5:00 PM",
            "Open daily, 9:00 AM - 5:00 PM",
            "Closed 24 Dec",
        ):
            with self.subTest(hours=hours):
                self.assertFalse(is_open_24_hours(hours))


if __name__ == "__main__":
    unittest.main()
