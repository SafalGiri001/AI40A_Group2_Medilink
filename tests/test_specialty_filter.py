import unittest
from unittest.mock import Mock, patch

from app.models.facility_model import FacilityModel
from tests.map_emergency_helpers import create_map_emergency_app
from tests.profile_specialty_helpers import (
    ROOT,
    doctor_row,
    create_profile_specialty_app,
)


class DoctorSpecialtyFilterTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_profile_specialty_app()
        self.client = self.app.test_client()
        self.controller.doctor_model = Mock()

    def _log_in(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def test_specialty_select_lists_db_specialties_and_preselects_query(self):
        self._log_in()
        model = self.controller.doctor_model
        model.search.return_value = [
            doctor_row(1, "Dr. Aarav Shrestha", "Cardiology"),
            doctor_row(2, "Dr. Sita Karki", "Cardiology"),
        ]
        model.specialties.return_value = ["Cardiology", "Neurology"]

        response = self.client.get("/doctors?specialty=Cardiology")

        self.assertEqual(response.status_code, 200)
        model.search.assert_called_once_with("", "Cardiology")
        html = response.get_data(as_text=True)
        self.assertIn('<option value="">All specialties</option>', html)
        self.assertIn('<option value="Cardiology" selected>Cardiology</option>', html)
        self.assertIn('<option value="Neurology">Neurology</option>', html)
        self.assertIn(
            'id="resultCount" role="status" aria-live="polite" aria-atomic="true">2 doctors found</p>',
            html,
        )
        self.assertIn('data-specialty="Cardiology"', html)
        self.assertIn('id="emptyState" hidden>', html)
        self.assertIn('class="clear-link" href="/doctors"', html)

    def test_keyword_and_specialty_are_forwarded_together(self):
        self._log_in()
        model = self.controller.doctor_model
        model.search.return_value = [doctor_row(3, "Dr. Aarav Shrestha", "Neurology")]
        model.specialties.return_value = ["Neurology"]

        response = self.client.get("/doctors?q=aarav&specialty=Neurology")

        self.assertEqual(response.status_code, 200)
        model.search.assert_called_once_with("aarav", "Neurology")
        html = response.get_data(as_text=True)
        self.assertIn('value="aarav"', html)
        self.assertIn('<option value="Neurology" selected>Neurology</option>', html)
        self.assertIn(
            'id="resultCount" role="status" aria-live="polite" aria-atomic="true">1 doctor found</p>',
            html,
        )
        self.assertIn('id="doctor-3"', html)

    def test_unknown_specialty_renders_empty_state_and_zero_count(self):
        self._log_in()
        model = self.controller.doctor_model
        model.search.return_value = []
        model.specialties.return_value = ["Cardiology", "Neurology"]

        response = self.client.get("/doctors?specialty=NotAReal")

        self.assertEqual(response.status_code, 200)
        model.search.assert_called_once_with("", "NotAReal")
        html = response.get_data(as_text=True)
        self.assertIn(
            'id="resultCount" role="status" aria-live="polite" aria-atomic="true">0 doctors found</p>',
            html,
        )
        self.assertIn(
            '<p class="empty-state" id="emptyState">No doctors match that search.',
            html,
        )

    def test_doctor_search_page_exposes_data_attributes_for_client_filter(self):
        self._log_in()
        model = self.controller.doctor_model
        model.search.return_value = [
            doctor_row(1, "Dr. Aarav Shrestha", "Cardiology", full_name="Dr. Aarav Shrestha")
        ]
        model.specialties.return_value = ["Cardiology"]

        response = self.client.get("/doctors")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('id="specialty" name="specialty"', html)
        self.assertIn('id="doctorList"', html)
        self.assertIn('id="suggestions"', html)
        self.assertIn('data-name="dr. aarav shrestha dr. aarav shrestha"', html)
        self.assertIn('data-specialty="Cardiology"', html)
        self.assertIn('data-specialties="Cardiology"', html)
        self.assertIn('data-available="true"', html)
        self.assertIn("js/doctor-search.js", html)

    def test_doctor_search_script_filters_cards_and_updates_count_and_empty_state(self):
        script = (ROOT / "app" / "static" / "js" / "doctor-search.js").read_text(
            encoding="utf-8"
        )
        for snippet in (
            'const specialtySelect = document.getElementById("specialty");',
            'specialtySelect.addEventListener("change", () => {',
            "const cardSpecialties = (card.dataset.specialties || card.dataset.specialty || \"\")",
            "card.hidden = !matches;",
            'resultCount.textContent = `${visible} doctor${visible === 1 ? "" : "s"} found`;',
            "if (emptyState) emptyState.hidden = visible > 0;",
            'const haystack = (card.dataset.search || card.dataset.name || "").toLowerCase();',
            'specialtySelect.value = "";',
        ):
            self.assertIn(snippet, script)


class HospitalDirectorySpecialtySearchTests(unittest.TestCase):
    @patch("app.models.facility_model.Database")
    def test_hospital_search_keyword_query_covers_specialty_field(self, database_cls):
        class FakeDatabase:
            def __init__(self):
                self.queries = []

            def fetch_all(self, query, params=None):
                self.queries.append((query, params))
                return []

            def close(self):
                pass

        fake_db = FakeDatabase()
        database_cls.return_value = fake_db

        results = FacilityModel().search_hospitals(q="cardiology")

        self.assertEqual(results, [])
        self.assertEqual(len(fake_db.queries), 3)
        for query, params in fake_db.queries:
            self.assertIn("specialty LIKE %s", query)
            self.assertIn("%cardiology%", params)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_find_care_renders_specialty_keyword_results(self, search):
        search.return_value = [
            {
                "id": "hospital-7",
                "name": "Om Hospital",
                "category": "specialty",
                "category_label": "Specialty Hospital",
                "specialty": "Cardiology",
                "services_summary": "Cardiology, Emergency",
                "city": "Kathmandu",
                "address": "Chabahil, Kathmandu",
                "phone": "+977-01-4566178",
                "hours_text": "Open 24 hours",
                "open_24_7": True,
                "emergency_available": 1,
                "lat": 27.7175,
                "lng": 85.3455,
            }
        ]
        app = create_map_emergency_app()
        client = app.test_client()

        response = client.get("/find-care?q=cardiology&type=hospital")

        self.assertEqual(response.status_code, 200)
        search.assert_called_once_with(q="cardiology", city="", open24=False)
        html = response.get_data(as_text=True)
        self.assertIn("1 hospital", html)
        self.assertIn("Om Hospital", html)
        self.assertIn("Cardiology", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_find_care_shows_empty_state_for_unmatched_keyword(self, search):
        search.return_value = []
        app = create_map_emergency_app()
        client = app.test_client()

        response = client.get("/find-care?q=not-a-specialty")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("No facilities found", html)
        self.assertIn(
            "No facilities match the selected filters. Try a different search or widen the search radius.",
            html,
        )


if __name__ == "__main__":
    unittest.main()
