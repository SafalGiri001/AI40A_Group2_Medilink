import unittest
from unittest.mock import Mock, patch

from app.models.doctor_model import DoctorModel
from tests.test_us29_doctor_availability import (
    ROOT,
    FakeDatabase,
    create_doctor_app,
    sample_profile,
)


class DoctorProfilePageTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_doctor_app()
        self.client = self.app.test_client()
        self.controller.doctor_model = Mock()
        self.controller.doctor_model.get_profile.return_value = sample_profile()
        self.controller.doctor_model.list_summaries.return_value = []
        self.controller.doctor_model.get_patient.return_value = {
            "id": 5,
            "full_name": "Asha Rai",
            "patient_code": "P-001",
        }

    def _log_in(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def test_doctor_profile_uses_singular_review_label_for_one_review(self):
        self._log_in()
        profile = sample_profile()
        profile["doctor"]["review_count"] = 1
        profile["doctor"]["rating"] = 4.0
        profile["reviews"] = [
            {
                "id": 1,
                "patient_name": "Alex",
                "rating": 4,
                "comment": "nice",
                "display_date": "21 Dec 2026",
                "edited": False,
                "is_own": False,
            }
        ]
        self.controller.doctor_model.get_profile.return_value = profile

        response = self.client.get("/doctors/1")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn(
            '<span id="doctorReviewCount">1</span> '
            '<span id="doctorReviewCountWord">review</span>',
            html,
        )
        self.assertIn(
            '<span id="reviewsCountLink">1</span> '
            '<span id="reviewsCountWord">review</span>',
            html,
        )

    def test_doctor_profile_links_hospital_when_hospital_id_present(self):
        self._log_in()
        profile = sample_profile()
        profile["doctor"]["hospital_id"] = 7
        self.controller.doctor_model.get_profile.return_value = profile

        response = self.client.get("/doctors/1")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn(
            '<a id="doctorHospital" href="/hospitalprofile/7">Demo Hospital</a>',
            html,
        )
        self.assertIn(
            '<a class="hospital-link" href="/hospitalprofile/7">Demo Hospital</a>',
            html,
        )

    def test_doctor_profile_omits_hospital_link_without_hospital_id(self):
        self._log_in()

        response = self.client.get("/doctors/1")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn(
            '<p class="doctor-hospital" id="doctorHospital">Demo Hospital</p>',
            html,
        )
        self.assertNotIn('href="/hospitalprofile/7"', html)

    def test_appointments_endpoints_require_login(self):
        self.assertEqual(self.client.get("/api/appointments").status_code, 401)
        self.assertEqual(
            self.client.post("/api/appointments", json={}).status_code, 401
        )


class DoctorProfileScriptTests(unittest.TestCase):
    def setUp(self):
        self.script = (
            ROOT / "app" / "static" / "js" / "doctor-profile.js"
        ).read_text(encoding="utf-8")

    def test_profile_script_restores_doctor_on_popstate_without_repushing(self):
        for snippet in (
            "async function loadDoctorFromDatabase(doctorId, { pushHistory = true } = {})",
            "if (pushHistory && window.history && window.history.pushState)",
            'window.addEventListener("popstate"',
            r"/^\/doctors\/(\d+)\/?$/",
            "loadDoctorFromDatabase(doctorId, { pushHistory: false })",
        ):
            self.assertIn(snippet, self.script)

    def test_profile_script_guards_stale_search_responses_with_skeleton(self):
        for snippet in (
            "let searchSequence = 0;",
            "const sequence = ++searchSequence;",
            "if (sequence !== searchSequence) return;",
            "showSearchLoading();",
            "search-skeleton-item",
        ):
            self.assertIn(snippet, self.script)

    def test_profile_script_uses_mediLink_overlay_and_dropdown_helpers(self):
        for snippet in (
            "showDropdown()",
            "hideDropdown()",
            "window.MediLink.showAnimated(searchDropdown)",
            "window.MediLink.hideAnimated(searchDropdown)",
            "window.MediLink.openOverlay(appointmentsModal",
            "window.MediLink.closeOverlay(appointmentsModal)",
            "appointmentsSkeleton()",
        ):
            self.assertIn(snippet, self.script)


class DoctorProfileModelTests(unittest.TestCase):
    @patch("app.models.doctor_model.Database")
    def test_get_profile_selects_hospital_id_and_reconciles_reviews(
        self, database_class
    ):
        doctor = {
            "id": 1,
            "hospital_id": 7,
            "rating": 4.8,
            "review_count": 0,
        }
        reviews = [
            {
                "id": 1,
                "user_id": 9,
                "patient_name": "Alex",
                "rating": 4,
                "comment": "nice",
                "created_at": "2026-12-20 09:30:00",
                "updated_at": None,
            },
            {
                "id": 2,
                "user_id": 10,
                "patient_name": "Sita",
                "rating": 5,
                "comment": "great",
                "created_at": "2026-12-21 09:30:00",
                "updated_at": None,
            },
        ]
        db = FakeDatabase(
            one_rows=[doctor],
            all_rows=[[], [], [], reviews, []],
        )
        database_class.return_value = db

        profile = DoctorModel().get_profile(1)

        profile_query = db.calls[0][1]
        self.assertIn("h.id AS hospital_id", profile_query)
        self.assertEqual(profile["doctor"]["hospital_id"], 7)
        self.assertEqual(profile["doctor"]["review_count"], 2)
        self.assertEqual(profile["doctor"]["rating"], 4.5)
        self.assertEqual(len(profile["reviews"]), 2)

    @patch("app.models.doctor_model.Database")
    def test_get_profile_keeps_summary_when_no_review_rows(self, database_class):
        doctor = {"id": 1, "hospital_id": 7, "rating": 4.8, "review_count": 3}
        db = FakeDatabase(one_rows=[doctor], all_rows=[[], [], [], [], []])
        database_class.return_value = db

        profile = DoctorModel().get_profile(1)

        self.assertEqual(profile["doctor"]["review_count"], 3)
        self.assertEqual(profile["doctor"]["rating"], 4.8)


if __name__ == "__main__":
    unittest.main()
