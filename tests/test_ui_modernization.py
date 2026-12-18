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
        self.assertIn("js/command-palette.js", base)
        self.assertIn("css/command-palette.css", base)
        self.assertIn('partials/command_palette.html', base)

    def test_header_and_footer_mark_current_page(self):
        header = read("app/templates/partials/site_header.html")
        self.assertIn('aria-current="page"', header)
        self.assertIn("data-command-open", header)
        self.assertIn('aria-haspopup="dialog"', header)
        self.assertIn('aria-keyshortcuts="Control+K Meta+K"', header)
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


class CommandPaletteTests(unittest.TestCase):
    def test_command_palette_markup_is_accessible(self):
        partial = read("app/templates/partials/command_palette.html")
        for token in (
            'role="dialog"',
            'aria-modal="true"',
            'role="combobox"',
            'role="listbox"',
            'aria-controls="commandResults"',
            "id=\"commandInput\"",
            "id=\"commandResults\"",
            "id=\"commandStatus\"",
            "data-authenticated",
            "Ctrl/Cmd+K",
        ):
            self.assertIn(token, partial)

    def test_command_palette_script_searches_pages_doctors_and_hospitals(self):
        script = read("app/static/js/command-palette.js")
        for token in (
            "/api/doctors/search?q=",
            "/api/hospitals/search?q=",
            "authenticated",
            "AbortController",
            "medilink:overlayclosed",
            "aria-activedescendant",
            "ArrowDown",
            "ArrowUp",
            "metaKey",
            "event.ctrlKey",
            "isOverlayOpen",
            "window.location.assign",
            "hospitalprofile/trauma/",
        ):
            self.assertIn(token, script)

    def test_command_palette_styles_and_reduced_motion(self):
        css = read("app/static/css/command-palette.css")
        for token in (
            ".command-trigger",
            ".command-overlay",
            ".command-dialog",
            ".command-item.is-active",
            "prefers-reduced-motion",
        ):
            self.assertIn(token, css)


if __name__ == "__main__":
    unittest.main()
