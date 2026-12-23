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

        @cls.app.route("/__ok-test")
        def ok_test():
            return "ok"

        @cls.app.route("/__too-large-test")
        def too_large_test():
            abort(413)

        @cls.app.route("/api/__forbidden-test")
        def api_forbidden_test():
            abort(403)

        @cls.app.route("/api/__crash-test")
        def api_crash_test():
            raise RuntimeError("api boom")

        @cls.app.route("/api/__method-test", methods=["POST"])
        def api_method_test():
            return "ok"

        @cls.app.route("/api/__too-large-test")
        def api_too_large_test():
            abort(413)

        @cls.app.route("/api/__form-test", methods=["POST"])
        def api_form_test():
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

    def test_405_and_413_render_custom_pages(self):
        response = self.client.get("/__form-test")
        self.assertEqual(response.status_code, 405)
        self.assertIn("Method not allowed", response.get_data(as_text=True))

        response = self.client.get("/__too-large-test")
        self.assertEqual(response.status_code, 413)
        self.assertIn("Upload too large", response.get_data(as_text=True))

    def test_api_errors_return_json(self):
        cases = (
            ("GET", "/api/__missing-route", None, 404, "not_found"),
            ("GET", "/api/__forbidden-test", None, 403, "forbidden"),
            ("GET", "/api/__crash-test", None, 500, "server_error"),
            ("GET", "/api/__method-test", None, 405, "method_not_allowed"),
            ("GET", "/api/__too-large-test", None, 413, "payload_too_large"),
            ("POST", "/api/__form-test", {}, 403, "csrf"),
        )
        for method, path, data, status, code in cases:
            with self.subTest(path=path):
                response = self.client.open(path, method=method, data=data)
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.content_type, "application/json")
                self.assertIn(code, response.get_json()["errors"])

    def test_sensitive_and_authenticated_responses_are_not_cached(self):
        response = self.client.get("/__ok-test")
        self.assertNotIn("Cache-Control", response.headers)
        self.assertEqual(
            response.headers["Permissions-Policy"],
            "camera=(), microphone=(), geolocation=(self)",
        )

        with self.client.session_transaction() as session:
            session["user_id"] = 7
        response = self.client.get("/__ok-test")
        self.assertEqual(response.headers["Cache-Control"], "no-store")

        response = self.client.get("/api/__missing-route")
        self.assertEqual(response.headers["Cache-Control"], "no-store")


if __name__ == "__main__":
    unittest.main()
