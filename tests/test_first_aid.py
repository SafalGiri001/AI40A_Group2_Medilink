import unittest
from unittest.mock import patch

from app import create_app
from app.models.first_aid_model import FirstAidModel


class FirstAidModelTests(unittest.TestCase):
    @patch("app.models.first_aid_model.Database")
    def test_find_guide_splits_steps_and_things_to_avoid(self, database):
        db = database.return_value
        db.fetch_one.return_value = {"guide_id": 3, "slug": "burns", "title": "Burns"}
        db.fetch_all.return_value = [
            {"item_type": "step", "item_order": 1, "content": "Cool the burn"},
            {"item_type": "avoid", "item_order": 1, "content": "Do not apply ice"},
            {"item_type": "step", "item_order": 2, "content": "Cover loosely"},
        ]

        guide = FirstAidModel().find_guide("burns")

        self.assertEqual(guide["slug"], "burns")
        self.assertEqual(guide["steps"], ["Cool the burn", "Cover loosely"])
        self.assertEqual(guide["avoid"], ["Do not apply ice"])
        db.close.assert_called_once()

    @patch("app.models.first_aid_model.Database")
    def test_find_guide_returns_none_for_unknown_slug(self, database):
        db = database.return_value
        db.fetch_one.return_value = None

        self.assertIsNone(FirstAidModel().find_guide("missing"))
        db.fetch_all.assert_not_called()
        db.close.assert_called_once()


class FirstAidGuidePageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()

    def setUp(self):
        self.client = self.app.test_client()

    @patch("app.controllers.pages_controller.FirstAidModel.find_guide")
    def test_guide_page_renders_steps_and_things_to_avoid(self, find_guide):
        find_guide.return_value = {
            "guide_id": 3,
            "slug": "burns",
            "title": "Burns",
            "icon": "flame",
            "category": "Injury",
            "description": "First aid for burns.",
            "introduction": "Act quickly and safely.",
            "steps": ["Cool the burn", "Cover loosely"],
            "avoid": ["Do not apply ice"],
        }

        response = self.client.get("/first-aid/burns")

        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn("Cool the burn", body)
        self.assertIn("Do not apply ice", body)
        find_guide.assert_called_once_with("burns")

    @patch(
        "app.controllers.pages_controller.FirstAidModel.find_guide",
        return_value=None,
    )
    def test_unknown_guide_returns_custom_404_page(self, find_guide):
        response = self.client.get("/first-aid/not-a-guide")

        self.assertEqual(response.status_code, 404)
        self.assertIn("Page not found", response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
