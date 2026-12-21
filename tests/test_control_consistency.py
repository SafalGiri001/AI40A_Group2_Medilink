import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


def rule_body(styles, selector):
    start = styles.index(selector + " {")
    return styles[start:styles.index("}", start)]


class ToolbarControlConsistencyTests(unittest.TestCase):
    EXPECTED_40PX = {
        "doctor-search.css": (".search-bar input,\n.search-bar select", ".search-bar button"),
        "hospitalsearch.css": (".field", ".search-bar .btn-primary-sm"),
        "map.css": (".facility-search", ".city-filter"),
        "dashboard.css": (".table-search input", ".table-select"),
        "prescription-records.css": (".rx-field input", ".rx-filter-date input"),
        "doctor-profile.css": (".search-input",),
        "vault.css": (".vault-search-box input", ".vault-filter-panel select"),
        "first_aid.css": (".search-box input", ".search-box .btn-primary"),
    }

    def test_search_and_filter_controls_share_40px_height(self):
        for filename, selectors in self.EXPECTED_40PX.items():
            styles = read(f"app/static/css/{filename}")
            for selector in selectors:
                with self.subTest(file=filename, selector=selector):
                    self.assertIn("height: 40px", rule_body(styles, selector))

    def test_search_icons_sit_in_the_shared_38px_inset(self):
        checks = {
            "dashboard.css": (".table-search i,\n.table-search svg", ".table-search input"),
            "first_aid.css": (".search-box > i,\n.search-box > svg", ".search-box input"),
            "map.css": (
                ".facility-search-icon",
                ".facility-search",
            ),
        }
        for filename, (icon_selector, input_selector) in checks.items():
            styles = read(f"app/static/css/{filename}")
            icon = rule_body(styles, icon_selector)
            field = rule_body(styles, input_selector)
            self.assertIn("left: 13px", icon)
            self.assertIn("width: 16px", icon)
            self.assertIn("height: 16px", icon)
            self.assertIn("0 38px", field)

    def test_filter_pills_and_compact_buttons_match_shared_scale(self):
        for path, selector, height, padding in (
            ("app/static/css/doctor-search.css", ".availability-toggle", "40px", "0 14px"),
            ("app/static/css/emergency-contact.css", ".ec-city-pill", "40px", "0 14px"),
            ("app/static/css/emergency-contact.css", ".ec-call-btn,\n.ec-direction-btn", "38px", "0 14px"),
            ("app/static/css/prescription-records.css", ".rx-filters .btn-outline-sm", "40px", None),
            ("app/static/css/health-history.css", ".health-filter-actions .btn-primary,\n.health-filter-actions .btn-outline-sm", "40px", None),
        ):
            with self.subTest(selector=selector):
                body = rule_body(read(path), selector)
                self.assertIn(f"height: {height}", body)
                if padding:
                    self.assertIn(f"padding: {padding}", body)

    def test_primary_actions_use_shared_padding_and_font_size(self):
        for path, selector in (
            ("app/static/css/emergency-qr.css", ".qr-btn"),
            ("app/static/css/vault.css", ".vault-upload-btn"),
            ("app/static/css/guide_detail.css", ".back-button"),
            ("app/static/css/first_aid.css", ".search-box .btn-primary"),
        ):
            with self.subTest(selector=selector):
                self.assertIn("padding: 0 18px", rule_body(read(path), selector))

        auth = rule_body(read("app/static/css/auth.css"), ".btn-submit")
        self.assertIn("height: 44px", auth)

    def test_facility_directory_reuses_shared_outline_button(self):
        styles = read("app/static/css/hospitalsearch.css")
        template = read("app/templates/hospitalsearch.html")
        self.assertNotIn("btn-secondary-sm", styles)
        self.assertNotIn("btn-secondary-sm", template)
        self.assertIn("btn-outline-sm", template)

    def test_dark_theme_styles_file_buttons_and_active_map_filter(self):
        theme = read("app/static/css/theme.css")
        self.assertIn('html[data-theme="dark"] input[type="file"]::file-selector-button {', theme)
        self.assertIn('html[data-theme="dark"] input[type="file"]::file-selector-button:hover {', theme)
        active = rule_body(theme, 'html[data-theme="dark"] .filter-btn.active')
        self.assertIn("background-color: var(--brand-blue-soft)", active)


if __name__ == "__main__":
    unittest.main()
