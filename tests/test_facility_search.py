import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from flask import Flask

from app.controllers.map_controller import MapController
from app.models.facility_model import FacilityModel
from app.utils.opening_hours import NEPAL_TZ, is_open_now


ROOT = Path(__file__).resolve().parents[1]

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


class _FakeFacilityDB:
    def __init__(self, hospitals=None, trauma=None):
        self.hospitals = hospitals or []
        self.trauma = trauma or []
        self.queries = []
        self.closed = False

    def fetch_all(self, query, params=None):
        self.queries.append((query, params))
        if "FROM hospitals" in query:
            return [dict(row) for row in self.hospitals]
        return [dict(row) for row in self.trauma]

    def close(self):
        self.closed = True


def _hospital_row(**overrides):
    row = {
        "id": 1,
        "name": "Everest Pharmacy",
        "facility_type": "pharmacy",
        "address": "Baneshwor, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-1111111",
        "specialty": "Pharmacy",
        "hours_badge": "Open daily, 6:00 AM - 9:00 PM",
        "latitude": 27.689,
        "longitude": 85.343,
    }
    row.update(overrides)
    return row


def _trauma_row(**overrides):
    row = {
        "id": 2,
        "name": "Bhaktapur Trauma Unit",
        "facility_type": "hospital",
        "address": "Durban Square, Bhaktapur",
        "city": "Bhaktapur",
        "phone": "+977-01-2222222",
        "specialty": "Emergency care",
        "trauma_level": "General Emergency Trauma",
        "trauma_capability": "general_emergency_trauma",
        "hours_badge": "Open daily, 9:00 AM - 5:00 PM",
        "emergency_available": 1,
        "emergency_24_7": 0,
        "verification_status": "verified",
        "source_url": "https://example.com/trauma",
        "last_verified": "2026-12-16",
        "latitude": 27.67,
        "longitude": 85.43,
    }
    row.update(overrides)
    return row


class FacilitySearchModelTests(unittest.TestCase):
    def test_text_query_matches_name_and_open_now_filters_closed_rows(self):
        open_row = _hospital_row()
        closed_row = _hospital_row(
            id=2,
            name="Himalaya Pharmacy",
            address="Patan, Lalitpur",
            city="Lalitpur",
            hours_badge="Open daily, 10:00 AM - 2:00 PM",
        )
        row_with_matching_address = _hospital_row(
            id=3,
            name="Bhaktapur Medical Store",
            address="Everest Road, Bhaktapur",
            city="Bhaktapur",
        )
        fake_db = _FakeFacilityDB(
            hospitals=[open_row, closed_row, row_with_matching_address]
        )
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel().find_all_facilities(
                "pharmacy", q="everest", open_now=True, now=NOW
            )

        self.assertTrue(fake_db.closed)
        self.assertEqual(
            [facility["name"] for facility in results],
            ["Everest Pharmacy", "Bhaktapur Medical Store"],
        )
        self.assertTrue(all(facility["openNow"] for facility in results))

    def test_open_now_excludes_closed_pharmacy_without_query(self):
        open_row = _hospital_row()
        closed_row = _hospital_row(
            id=2,
            name="Closed Pharmacy",
            hours_badge="Open daily, 10:00 AM - 2:00 PM",
        )
        fake_db = _FakeFacilityDB(hospitals=[open_row, closed_row])
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel().find_all_facilities(
                "pharmacy", open_now=True, now=NOW
            )

        self.assertEqual([facility["name"] for facility in results], ["Everest Pharmacy"])

    def test_trauma_rows_expose_open_now_from_hours(self):
        fake_db = _FakeFacilityDB(trauma=[_trauma_row()])
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel().find_all_facilities(
                "trauma", q="bhaktapur", open_now=True, now=NOW
            )

        self.assertEqual(len(results), 1)
        self.assertIs(results[0]["openNow"], True)
        self.assertIs(results[0]["emergency247"], False)

    def test_duplicate_hospital_rows_keep_the_verified_trauma_entry(self):
        fake_db = _FakeFacilityDB(
            hospitals=[
                _hospital_row(
                    id=4,
                    name="Bhaktapur Trauma Unit",
                    facility_type="hospital",
                    specialty="",
                )
            ],
            trauma=[_trauma_row()],
        )
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel().find_all_facilities()

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["type"], "trauma")


class FacilitySearchApiTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask("medilink-facility-search-tests")
        with patch("app.controllers.map_controller.FacilityModel") as model_class:
            self.model = model_class.return_value
            self.model.find_all_facilities.return_value = []
            self.controller = MapController()
        self.app.add_url_rule(
            "/api/facilities", "api_facilities", self.controller.api_facilities
        )
        self.client = self.app.test_client()

    def test_api_passes_search_query_and_open_now_flag_to_model(self):
        response = self.client.get(
            "/api/facilities?type=pharmacy&city=Kathmandu&q=everest&openNow=true"
        )

        self.assertEqual(response.status_code, 200)
        self.model.find_all_facilities.assert_called_once_with(
            "pharmacy", "Kathmandu", q="everest", open_now=True
        )
        self.assertEqual(response.get_json(), {"facilities": [], "count": 0})

    def test_api_treats_missing_open_now_as_false(self):
        self.client.get("/api/facilities")

        self.model.find_all_facilities.assert_called_once_with(
            "", "", q="", open_now=False
        )


class FacilitySearchMarkupTests(unittest.TestCase):
    def test_map_page_has_search_input_and_open_now_toggle(self):
        html = (ROOT / "app" / "templates" / "map.html").read_text(encoding="utf-8")
        self.assertIn('id="facilitySearch"', html)
        self.assertIn('id="openNowToggle"', html)
        self.assertIn("Open now", html)

    def test_map_script_filters_by_search_and_open_now(self):
        script = (ROOT / "app" / "static" / "js" / "map.js").read_text(encoding="utf-8")
        self.assertIn("facility.openNow === true", script)
        self.assertIn('searchParams.set("q"', script)
        self.assertIn('searchParams.set("openNow"', script)

    def test_map_script_filters_by_facility_tags(self):
        script = (ROOT / "app" / "static" / "js" / "map.js").read_text(encoding="utf-8")
        self.assertIn("function facilityMatchesType(facility, type)", script)
        self.assertIn("facility.tags", script)
        self.assertIn('capability === "dedicated_trauma_center"', script)
        self.assertIn('["hospital", "trauma"]', script)

    def test_map_script_shows_distance_only_when_device_location_shared(self):
        script = (ROOT / "app" / "static" / "js" / "map.js").read_text(encoding="utf-8")
        for snippet in (
            "function facilityDistanceKm(facility)",
            "if (!userCoordinates) return null;",
            'rows.push(["Distance", detailDistance(facility)])',
            "km away",
        ):
            self.assertIn(snippet, script)
        self.assertNotIn('f.type === "pharmacy" || proximityEnabled', script)

    def test_map_details_link_to_hospital_and_trauma_profiles(self):
        script = (ROOT / "app" / "static" / "js" / "map.js").read_text(encoding="utf-8")
        for snippet in (
            "function profileUrl(facility)",
            r"^trauma-(\d+)$",
            "`/hospitalprofile/trauma/${traumaMatch[1]}`",
            "`/hospitalprofile/${hospitalMatch[1]}`",
            "View Hospital Profile",
            "View Trauma Center Profile",
        ):
            self.assertIn(snippet, script)


if __name__ == "__main__":
    unittest.main()
