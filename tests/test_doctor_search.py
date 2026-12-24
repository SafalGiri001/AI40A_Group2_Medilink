import unittest
from unittest.mock import Mock, patch

from app.controllers.doctor_controller import DoctorController
from app.models.doctor_model import DoctorModel
from tests.profile_specialty_helpers import doctor_row
from tests.test_us29_doctor_availability import (
    ROOT,
    FakeDatabase,
    create_doctor_app,
)


class DoctorSearchSpecialtyTests(unittest.TestCase):
    @patch("app.models.doctor_model.Database")
    def test_search_returns_all_specialties_for_client_filtering(self, database_class):
        row = {
            "id": 1,
            "full_name": "Dr. Maya Shrestha",
            "short_name": "Dr. Maya Shrestha",
            "specialty": "Cardiology",
            "specialties_list": "Cardiology||General Medicine",
            "qualification": "MBBS",
            "rating": "4.8",
            "review_count": 5,
            "experience_years": 10,
            "experience_label": "10 years experience",
            "opd_fee_usd": 30,
            "opd_fee_npr": 900,
            "image_url": "/img.jpg",
            "available": 1,
            "hospital_id": 2,
            "hospital_name": "Demo Hospital",
            "slots_today": 2,
            "next_slot_date": None,
        }
        fallback_row = {**row, "id": 2, "specialties_list": None}
        db = FakeDatabase(all_rows=[[row, fallback_row]])
        database_class.return_value = db
        model = DoctorModel()

        results = model.search()

        self.assertEqual(
            results[0]["specialties"], ["Cardiology", "General Medicine"]
        )
        self.assertEqual(results[1]["specialties"], ["Cardiology"])
        self.assertNotIn("specialties_list", results[0])
        self.assertEqual(results[0]["hospital_id"], 2)
        self.assertEqual(results[0]["slots_today"], 2)
        self.assertIsNone(results[0]["next_slot_date"])
        self.assertIn("GROUP_CONCAT", db.calls[0][1])

    @patch("app.models.doctor_model.Database")
    def test_search_uses_legacy_specialty_and_tag_columns(self, database_class):
        row = {
            "id": 1,
            "full_name": "Dr. Maya Shrestha",
            "short_name": "Dr. Maya Shrestha",
            "specialty": "Cardiology",
            "specialties_list": None,
            "qualification": "MBBS",
            "rating": "4.8",
            "review_count": 5,
            "experience_years": 10,
            "experience_label": "10 years experience",
            "opd_fee_usd": 30,
            "opd_fee_npr": 900,
            "image_url": "/img.jpg",
            "available": 1,
            "hospital_id": 2,
            "hospital_name": "Demo Hospital",
            "slots_today": 0,
            "next_slot_date": "2026-12-28",
        }
        db = FakeDatabase(all_rows=[[row]])
        database_class.return_value = db
        model = DoctorModel()

        results = model.search(keyword="cardio", specialty="Cardiology")

        _, sql, params = db.calls[0]
        self.assertIn("d.specialty LIKE %s", sql)
        self.assertIn("doctor_specialties", sql)
        self.assertIn("tag_name LIKE %s", sql)
        self.assertIn("h.id AS hospital_id", sql)
        self.assertIn("CURDATE()", sql)
        self.assertNotIn("JOIN specialties", sql)
        self.assertEqual(params, ("%cardio%",) * 5 + ("%Cardiology%",) * 2)
        self.assertEqual(results[0]["specialties"], ["Cardiology"])
        self.assertEqual(results[0]["next_slot_date"], "2026-12-28")

    def test_search_markup_and_script_use_all_specialties(self):
        template = (
            ROOT / "app" / "templates" / "doctor-search.html"
        ).read_text(encoding="utf-8")
        script = (
            ROOT / "app" / "static" / "js" / "doctor-search.js"
        ).read_text(encoding="utf-8")
        self.assertIn("data-specialties=", template)
        self.assertIn("doctor_specialties|join(' ')", template)
        self.assertIn("card.dataset.specialties", script)
        self.assertIn('split("|")', script)
        self.assertIn(
            "cardSpecialties.includes(specialty.trim().toLowerCase())", script
        )


class DoctorSearchPageTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_doctor_app()
        self.client = self.app.test_client()
        self.controller.doctor_model = Mock()

    def _log_in(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def test_search_normalizes_slot_availability_and_next_opening(self):
        self._log_in()
        today_row = doctor_row(1, "Dr. Aarav Shrestha", "Cardiology")
        today_row.update(
            {
                "hospital_id": 7,
                "specialties": ["Cardiology", "General Medicine"],
                "slots_today": "2",
                "next_slot_date": None,
            }
        )
        next_row = doctor_row(2, "Dr. Sita Karki", "Neurology")
        next_row.update(
            {
                "hospital_id": 8,
                "specialties": ["Neurology"],
                "slots_today": 0,
                "next_slot_date": "2026-12-28",
            }
        )
        open_row = doctor_row(3, "Dr. Bibek Thapa", "Orthopedics")
        open_row.update({"slots_today": 0, "next_slot_date": None})
        self.controller.doctor_model.search.return_value = [
            today_row,
            next_row,
            open_row,
        ]
        self.controller.doctor_model.specialties.return_value = [
            "Cardiology",
            "Neurology",
            "Orthopedics",
        ]

        response = self.client.get("/doctors")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('id="doctorSearchForm"', html)
        self.assertIn('role="status" aria-live="polite" aria-atomic="true"', html)
        self.assertIn('id="availableOnlyToggle"', html)
        self.assertIn('aria-pressed="false"', html)
        self.assertIn('data-specialties="Cardiology|General Medicine"', html)
        self.assertIn('data-available="true"', html)
        self.assertIn('data-favorite-doctor="1"', html)
        self.assertIn('data-doctor-name="Dr. Aarav Shrestha"', html)
        self.assertIn(
            '<a class="hospital-link" href="/hospitalprofile/7">'
            "City General Hospital</a>",
            html,
        )
        self.assertIn("<span>2 slots today</span>", html)
        self.assertIn("<span>Next opening Mon, 28 Dec</span>", html)
        self.assertIn("<span>Accepting bookings</span>", html)
        self.assertIn('id="doctorSkeleton" aria-hidden="true" hidden', html)

    def test_search_formats_iso_dates_and_ignores_invalid_values(self):
        self.assertEqual(
            DoctorController._format_slot_date("2026-12-28"), "Mon, 28 Dec"
        )
        self.assertEqual(
            DoctorController._format_slot_date("2026-12-28T09:30:00"),
            "Mon, 28 Dec",
        )
        self.assertEqual(DoctorController._format_slot_date(""), "")
        self.assertEqual(DoctorController._format_slot_date(None), "")
        self.assertEqual(DoctorController._format_slot_date("not-a-date"), "")


class DoctorSearchScriptAndStyleTests(unittest.TestCase):
    def test_template_keeps_portal_shell_and_page_scripts_block(self):
        template = (
            ROOT / "app" / "templates" / "doctor-search.html"
        ).read_text(encoding="utf-8")
        self.assertIn('{% extends "portal_base.html" %}', template)
        self.assertIn("{% block page_scripts %}", template)
        self.assertIn("portal.css", template)

    def test_script_wires_live_filters_skeleton_availability_and_favorites(self):
        script = (
            ROOT / "app" / "static" / "js" / "doctor-search.js"
        ).read_text(encoding="utf-8")
        for snippet in (
            "const ui = window.MediLink;",
            "ui.showAnimated(suggestions)",
            "ui.hideAnimated(suggestions)",
            "function setSkeleton(show)",
            "function queueLiveFilter()",
            "const terms = input.value",
            "const matchesAvailability = !availableOnly || card.dataset.available === \"true\";",
            'availableToggle.setAttribute("aria-pressed", String(availableOnly));',
            "function restartReveal()",
            "const FAVORITES_KEY = \"medilink.favoriteDoctors\";",
            "window.localStorage.setItem(",
            "ui.toast(",
            "ui.prefersReducedMotion",
        ):
            self.assertIn(snippet, script)

    def test_styles_cover_results_controls_skeleton_and_reduced_motion(self):
        styles = (
            ROOT / "app" / "static" / "css" / "doctor-search.css"
        ).read_text(encoding="utf-8")
        for snippet in (
            ".results-meta",
            ".availability-toggle",
            ".favorite-btn",
            ".live-dot",
            ".doctor-skeleton[hidden]",
            ".skeleton-line",
            ".doctor-card-link::after",
            "@media (max-width: 1100px)",
            "@media (max-width: 820px)",
            "@media (max-width: 560px)",
            "@media (prefers-reduced-motion: reduce)",
        ):
            self.assertIn(snippet, styles)


class DoctorRouteAccessTests(unittest.TestCase):
    def test_doctor_routes_require_login(self):
        app, _ = create_doctor_app()
        client = app.test_client()
        for path in ("/doctors", "/find-hospital", "/doctors/1"):
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/login", response.headers["Location"])

        api_cases = [
            ("GET", "/api/doctors/search"),
            ("GET", "/api/doctors/1"),
            ("GET", "/api/appointments"),
            ("POST", "/api/appointments"),
            ("POST", "/api/doctors/1/reviews"),
        ]
        for method, path in api_cases:
            with self.subTest(method=method, path=path):
                response = client.open(path, method=method)
                self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
