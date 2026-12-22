import unittest
from pathlib import Path

from app import create_app


ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


class SharedNavigationPolishTests(unittest.TestCase):
    def test_base_layout_has_skip_link_main_landmark_and_back_to_top(self):
        base = read("app/templates/base.html")
        self.assertIn('<a class="skip-link" href="#main-content">Skip to main content</a>', base)
        self.assertIn('id="main-content"', base)
        self.assertIn('class="main-content" tabindex="-1"', base)
        self.assertIn('id="backToTop"', base)
        self.assertIn('aria-label="Back to top"', base)

    def test_header_and_footer_mark_current_page(self):
        header = read("app/templates/partials/site_header.html")
        self.assertIn('aria-current="page"', header)
        self.assertNotIn("data-command-open", header)
        footer = read("app/templates/partials/site_footer.html")
        self.assertIn('aria-current="page"', footer)

    def test_base_js_supports_scroll_chrome_and_skip_reduced_motion(self):
        base_js = read("app/static/js/base.js")
        self.assertIn("is-scrolled", base_js)
        self.assertIn("window.scrollY < 420", base_js)
        self.assertIn("prefersReducedMotion() ? \"auto\" : \"smooth\"", base_js)
        self.assertIn("--site-header-h", base_js)

    def test_base_css_has_skip_link_back_to_top_and_reduced_motion(self):
        base_css = read("app/static/css/base.css")
        for token in (
            ".skip-link",
            ".back-to-top",
            ".top-header.is-scrolled",
            ".nav-link[aria-current=\"page\"]",
            "prefers-reduced-motion",
        ):
            self.assertIn(token, base_css)


class ContactPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()

    def test_contact_page_renders_support_channels_and_is_linked_everywhere(self):
        response = self.app.test_client().get("/contact")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        for token in (
            "Contact MediLink",
            "Medical emergencies",
            "102",
            "Open GitHub Issues",
            "https://github.com/SafalGiri001/AI40A_Group2_Medilink/issues",
            "About this support channel",
            'href="/contact"',
            'class="active-footer" aria-current="page">Contact</a>',
        ):
            self.assertIn(token, body)

        self.assertIn("url_for('pages.contact')", read("app/templates/partials/site_footer.html"))
        for path in (
            "app/templates/partials/auth_header.html",
            "app/templates/emergency-support.html",
            "app/templates/profilemanagement.html",
            "app/templates/privacy-policy.html",
        ):
            self.assertIn("url_for('pages.contact')", read(path), path)
            self.assertNotIn("#contact", read(path), path)

        self.assertNotIn('id="contact"', read("app/templates/about.html"))


if __name__ == "__main__":
    unittest.main()
