import re
import unittest
from unittest.mock import patch

from tests.profile_specialty_helpers import (
    create_profile_specialty_app,
    sample_hospital,
)


class HospitalProfilePageTests(unittest.TestCase):
    def setUp(self):
        self.app, _ = create_profile_specialty_app()
        self.client = self.app.test_client()

    def _log_in(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 7
            session["user_name"] = "Asha Rai"

    @patch("app.controllers.hospital_controller.HospitalModel.get_patient_name")
    @patch("app.controllers.hospital_controller.HospitalModel.get_reviews")
    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    def test_hospital_profile_renders_sections_reviews_and_navigation(
        self, get_by_id, get_reviews, get_patient_name
    ):
        self._log_in()
        get_by_id.return_value = sample_hospital()
        get_patient_name.return_value = "Asha Rai"
        get_reviews.return_value = [
            {
                "id": 3,
                "rating": 5,
                "comment": "Excellent cardiac care.",
                "patient_name": "Asha Rai",
                "display_date": "22 Dec 2026",
                "edited": False,
                "is_own": True,
            },
            {
                "id": 4,
                "rating": 3,
                "comment": "Long waiting time.",
                "patient_name": "Ram Thapa",
                "display_date": "20 Dec 2026",
                "edited": True,
                "is_own": False,
            },
        ]

        response = self.client.get("/hospitalprofile/10")

        self.assertEqual(response.status_code, 200)
        get_by_id.assert_called_once_with(10)
        get_reviews.assert_called_once_with(10, 7)
        html = response.get_data(as_text=True)
        for snippet in (
            "Norvic International Hospital",
            "Hospital profile",
            'class="portal-shell"',
            'id="portalMenu"',
            'id="portalMenuHandle"',
            'class="top-header"',
            'class="page-footer"',
            "css/portal.css",
            "css/hp_style.css",
            "js/portal-menu.js",
            "Departments &amp; specialties",
            "Cardiology",
            "Dr. Aarav Shrestha",
            "Consultant Cardiologist",
            "Hospital facilities",
            "ICU",
            "Open in Navigation",
            "map?lat=27.68994&amp;lng=85.3189355&amp;q=Norvic+International+Hospital",
            'href="tel:+977015970032"',
            'href="tel:+977015970033"',
            "Open 24 hours",
            "Emergency contact",
            "+977-01-5970033",
            "Find nearby emergency care",
            'href="/emergencyfinder"',
            'href="/hospitalsearch"',
        ):
            self.assertIn(snippet, html)
        self.assertIn('id="hospitalReviews"', html)
        self.assertIn("Rated 4.0 out of 5 from 2 reviews.", html)
        self.assertIn("Your review", html)
        self.assertIn('id="hospitalReviewFormTitle">Edit your review</h3>', html)
        self.assertIn("Save changes", html)
        self.assertIn("js/hospital-reviews.js", html)
        self.assertNotIn('href="/hospitalprofile" class="menu-link', html)
        self.assertNotIn('class="sidebar"', html)
        self.assertNotIn('class="topbar"', html)
        self.assertNotIn('href="#"', html)
        self.assertNotIn("google.com/maps", html)

        navigation_link = re.search(
            r'<a\s+href="([^"]+)"\s+class="btn-directions"\s*>',
            html,
        )
        self.assertIsNotNone(navigation_link)
        href = navigation_link.group(1).replace("&amp;", "&")
        self.assertTrue(href.startswith("/map?"), href)
        self.assertIn("lat=27.68994", href)
        self.assertIn("lng=85.3189355", href)
        self.assertIn("q=Norvic", href)

    @patch("app.controllers.hospital_controller.HospitalModel.get_reviews")
    @patch("app.controllers.hospital_controller.HospitalModel.get_default")
    def test_default_hospital_profile_for_guest_shows_login_prompt(
        self, get_default, get_reviews
    ):
        hospital = sample_hospital()
        hospital.update(
            {"id": 1, "name": "City General Hospital", "is_trauma": False}
        )
        hospital.pop("latitude")
        hospital.pop("longitude")
        hospital["departments"] = []
        hospital["facilities"] = []
        get_default.return_value = hospital
        get_reviews.return_value = []

        response = self.client.get("/hospitalprofile")

        self.assertEqual(response.status_code, 200)
        get_default.assert_called_once_with()
        html = response.get_data(as_text=True)
        self.assertIn("City General Hospital", html)
        self.assertIn("Services &amp; specialties", html)
        self.assertIn("No patient reviews yet.", html)
        self.assertIn("Share your experience at this hospital.", html)
        self.assertIn('href="/login"', html)
        self.assertIn("Log in", html)
        self.assertNotIn('id="hospitalReviewForm"', html)
        self.assertIn("map?q=City+General+Hospital", html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_reviews", return_value=[])
    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    def test_hospital_profile_renders_photo_from_static_assets(
        self, get_by_id, get_reviews
    ):
        get_by_id.return_value = {
            "id": 4,
            "name": "Test Hospital",
            "facility_type": "hospital",
            "city": "Kathmandu",
            "overview": "Overview",
            "address": "Test address",
            "phone": "123",
            "opd_hours": "8-5",
            "er_hours": "24 hours",
            "emergency_phone": "911",
            "photo": "images/hospitals/norvic-international-hospital.jpg",
            "departments": [],
            "facilities": [],
        }

        response = self.client.get("/hospitalprofile/4")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn(
            'class="hospital-cover hospital-cover-photo"',
            html,
        )
        self.assertIn(
            'src="/static/images/hospitals/norvic-international-hospital.jpg"',
            html,
        )
        self.assertIn('alt="Photo of Test Hospital"', html)
        self.assertNotIn('class="hospital-cover" aria-hidden="true"', html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_reviews", return_value=[])
    @patch("app.controllers.hospital_controller.HospitalModel.get_default")
    def test_default_hospital_profile_renders_empty_states(
        self, get_default, get_reviews
    ):
        get_default.return_value = {
            "id": 1,
            "name": "Default Hospital",
            "facility_type": "hospital",
            "city": "Lalitpur",
            "overview": None,
            "address": None,
            "phone": None,
            "opd_hours": None,
            "er_hours": None,
            "emergency_phone": None,
            "departments": [],
            "facilities": [],
        }

        response = self.client.get("/hospitalprofile")

        self.assertEqual(response.status_code, 200)
        get_default.assert_called_once_with()
        html = response.get_data(as_text=True)
        self.assertIn("Default Hospital", html)
        self.assertIn("Overview not available yet.", html)
        self.assertIn("Department details are not listed", html)
        self.assertIn("Facility details are not listed", html)
        self.assertIn("Contact local emergency services", html)
        self.assertIn('class="hospital-cover" aria-hidden="true"', html)
        self.assertNotIn("hospital-cover-photo", html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_trauma_by_id")
    @patch("app.controllers.hospital_controller.HospitalModel.get_reviews")
    def test_trauma_profile_renders_emergency_hours_and_emergency_actions(
        self, get_reviews, get_trauma_by_id
    ):
        hospital = sample_hospital()
        hospital.update(
            {
                "id": 53,
                "name": "Bir Hospital",
                "is_trauma": True,
                "facility_type": "trauma",
                "emergency_phone": "+977-01-5321119",
                "er_hours": "Open 24 hours",
                "opd_hours": "",
            }
        )
        get_trauma_by_id.return_value = hospital
        get_reviews.return_value = []

        response = self.client.get("/hospitalprofile/trauma/53")

        self.assertEqual(response.status_code, 200)
        get_trauma_by_id.assert_called_once_with(53)
        html = response.get_data(as_text=True)
        self.assertIn("Trauma center profile", html)
        self.assertIn("Bir Hospital", html)
        self.assertIn("Emergency department", html)
        self.assertIn("Find nearby emergency care", html)
        self.assertIn('href="/emergencyfinder"', html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_reviews", return_value=[])
    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    def test_pharmacy_facility_profile_renders_with_pharmacy_labels(
        self, get_by_id, get_reviews
    ):
        hospital = sample_hospital()
        hospital.update(
            {
                "id": 12,
                "name": "Life Style Medical Hall",
                "facility_type": "pharmacy",
                "specialty": "Prescription medicines & health supplies",
                "services": [],
                "tags": "",
                "departments": [],
                "facilities": [],
                "opd_hours": "",
                "er_hours": "",
                "hours_badge": "Open daily, 7:30 AM - 8:30 PM",
                "emergency_phone": None,
            }
        )
        get_by_id.return_value = hospital

        response = self.client.get("/hospitalprofile/12")

        self.assertEqual(response.status_code, 200)
        get_by_id.assert_called_once_with(12)
        get_reviews.assert_called_once_with(12, None)
        html = response.get_data(as_text=True)
        for snippet in (
            "Pharmacy profile",
            "Life Style Medical Hall",
            "Pharmacy services",
            "Prescription medicines &amp; health supplies",
            "Pharmacy hours",
            "Open daily, 7:30 AM - 8:30 PM",
            "Call pharmacy",
            "Find Care",
            'href="/find-care"',
            "Browse care directory",
            "Share your experience at this pharmacy.",
            "Open in Navigation",
        ):
            self.assertIn(snippet, html)
        self.assertNotIn("Outpatient clinics", html)
        self.assertNotIn("Emergency department", html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    def test_missing_hospital_profile_returns_404(self, get_by_id):
        get_by_id.return_value = None

        response = self.client.get("/hospitalprofile/999999")

        self.assertEqual(response.status_code, 404)
        get_by_id.assert_called_once_with(999999)

    @patch("app.controllers.hospital_controller.HospitalModel.get_trauma_by_id")
    def test_missing_trauma_profile_returns_404(self, get_trauma_by_id):
        get_trauma_by_id.return_value = None

        response = self.client.get("/hospitalprofile/trauma/999999")

        self.assertEqual(response.status_code, 404)
        get_trauma_by_id.assert_called_once_with(999999)


if __name__ == "__main__":
    unittest.main()
