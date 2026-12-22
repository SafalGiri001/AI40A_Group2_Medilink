import unittest
from pathlib import Path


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


if __name__ == "__main__":
    unittest.main()
