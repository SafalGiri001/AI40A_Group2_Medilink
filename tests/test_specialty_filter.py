import unittest
from unittest.mock import Mock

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
    def test_hospital_directory_keyword_search_covers_specialty_field(self):
        script = (
            ROOT / "app" / "static" / "js" / "hospitalsearch.js"
        ).read_text(encoding="utf-8")
        for snippet in (
            "[h.name, h.address, h.city, h.specialty, h.services, h.phone]",
            "No matching facilities found.",
            '$("mlDetailSpecialty").textContent = h?.specialty || "—";',
        ):
            self.assertIn(snippet, script)


if __name__ == "__main__":
    unittest.main()
