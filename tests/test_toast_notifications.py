import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


class ToastFeedbackTests(unittest.TestCase):
    def test_toast_region_and_api_exist(self):
        base = read("app/templates/base.html")
        self.assertIn('id="toastRegion"', base)
        self.assertIn('aria-live="polite"', base)
        base_js = read("app/static/js/base.js")
        self.assertIn("toast(message, options = {})", base_js)
        self.assertIn("is-leaving", base_js)
        self.assertIn("options.onDismiss", base_js)

    def test_toast_styles_and_saved_doctor_feedback(self):
        base_css = read("app/static/css/base.css")
        for token in (
            ".toast-region",
            ".toast-success",
            ".toast-progress",
            ".toast.is-paused",
            "@keyframes toast-in",
            "@keyframes toast-out",
        ):
            self.assertIn(token, base_css)
        doctor_search = read("app/static/js/doctor-search.js")
        self.assertIn("saved to your doctors", doctor_search)
        self.assertIn("removed from saved doctors", doctor_search)
        self.assertIn("ui.toast(", doctor_search)


if __name__ == "__main__":
    unittest.main()
