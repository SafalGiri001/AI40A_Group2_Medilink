import unittest

from flask import abort

from app import create_app


class ErrorPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()

        @cls.app.route("/__forbidden-test")
        def forbidden_test():
            abort(403)

        @cls.app.route("/__crash-test")
        def crash_test():
            raise RuntimeError("boom")

        @cls.app.route("/__form-test", methods=["POST"])
        def form_test():
            return "ok"

    def setUp(self):
        self.client = self.app.test_client()

    def test_404_renders_custom_page(self):
        response = self.client.get("/__definitely-not-a-real-page__")
        self.assertEqual(response.status_code, 404)
        body = response.get_data(as_text=True)
        self.assertIn("Page not found", body)
        self.assertIn("Back to homepage", body)

    def test_403_renders_custom_page(self):
        response = self.client.get("/__forbidden-test")
        self.assertEqual(response.status_code, 403)
        self.assertIn("Access denied", response.get_data(as_text=True))

    def test_missing_csrf_token_returns_403_page(self):
        response = self.client.post("/__form-test", data={})
        self.assertEqual(response.status_code, 403)
        self.assertIn("Access denied", response.get_data(as_text=True))

    def test_500_renders_custom_page(self):
        response = self.client.get("/__crash-test")
        self.assertEqual(response.status_code, 500)
        self.assertIn("Something went wrong", response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
