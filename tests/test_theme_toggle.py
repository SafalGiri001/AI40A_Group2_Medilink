import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


class ThemeToggleTests(unittest.TestCase):
    def test_base_layout_applies_saved_theme_before_paint_and_loads_theme_css(self):
        base = read("app/templates/base.html")
        self.assertIn('<html lang="en" data-theme="light">', base)
        self.assertIn('localStorage.getItem("medilink.theme")', base)
        self.assertIn("document.documentElement.dataset.theme = theme", base)
        self.assertIn("css/theme.css", base)
        self.assertLess(base.index("{% block styles %}"), base.index("css/theme.css"))

    def test_theme_toggle_markup_and_placement(self):
        partial = read("app/templates/partials/theme_toggle.html")
        for token in (
            "data-theme-toggle",
            'aria-pressed="false"',
            "Switch to dark theme",
            "theme-icon-moon",
            "theme-icon-sun",
            'data-lucide="moon"',
            'data-lucide="sun"',
        ):
            self.assertIn(token, partial)

        header = read("app/templates/partials/site_header.html")
        self.assertIn('partials/theme_toggle.html', header)
        self.assertIn("header-actions", header)
        self.assertGreater(
            header.index("partials/theme_toggle.html"),
            header.index("user-chip"),
        )
        self.assertIn(
            "partials/theme_toggle.html",
            read("app/templates/partials/auth_header.html"),
        )
        for admin in (
            "adminmanagement",
            "admin-users",
            "admin-emergency",
            "admin-hospitals",
        ):
            with self.subTest(admin=admin):
                self.assertIn(
                    "partials/theme_toggle.html",
                    read(f"app/templates/{admin}.html"),
                )

    def test_base_js_persists_and_syncs_theme_controls(self):
        base_js = read("app/static/js/base.js")
        for token in (
            'THEME_KEY = "medilink.theme"',
            'querySelectorAll("[data-theme-toggle]")',
            'setAttribute("aria-pressed"',
            'setAttribute("content", dark ? "#0b0c0e" : "#2563eb")',
            "localStorage.setItem(THEME_KEY, next)",
            'addEventListener("storage"',
        ):
            self.assertIn(token, base_js)

    def test_theme_css_defines_gray_black_dark_palette_and_toggle(self):
        styles = read("app/static/css/theme.css")
        for token in (
            'html[data-theme="dark"]',
            "--bg-page: #0b0c0e",
            "--bg-surface: #15171a",
            "--text-primary: #f2f4f7",
            ".theme-toggle",
            ".theme-icon-sun",
            "@media (prefers-reduced-motion: reduce)",
        ):
            self.assertIn(token, styles)
        self.assertNotIn("#08111f", styles)

    def test_ambient_background_is_pinned_to_viewport_for_all_pages(self):
        base_css = read("app/static/css/base.css")
        body_rule = base_css.split("body {", 1)[1].split("}", 1)[0]
        self.assertIn("radial-gradient(", body_rule)
        self.assertIn("background-attachment: fixed;", body_rule)


if __name__ == "__main__":
    unittest.main()
