import unittest
from unittest.mock import patch

from tests.map_emergency_helpers import create_map_emergency_app


class EmergencyContactsFlowTests(unittest.TestCase):
    def setUp(self):
        self.app = create_map_emergency_app()
        self.client = self.app.test_client()

    @patch("app.models.emergency_contact_model.EmergencyContactModel.grouped")
    def test_emergency_contacts_api_returns_grouped_contacts(self, grouped):
        grouped.return_value = [
            {
                "category": "Ambulance Services",
                "items": [
                    {
                        "title": "National Ambulance Service",
                        "desc": "24/7 emergency medical transport",
                        "phone": "102",
                    }
                ],
            }
        ]
        response = self.client.get("/api/emergency-contacts")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()[0]["category"], "Ambulance Services")

    def test_emergency_contact_and_support_pages_render_search_ui(self):
        for path in ("/emergency-contact", "/emergency-support"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            html = response.get_data(as_text=True)
            self.assertIn('id="searchInput"', html)
            self.assertIn('id="sectionsContainer"', html)
            self.assertIn("js/emergency-contact.js", html)


if __name__ == "__main__":
    unittest.main()
