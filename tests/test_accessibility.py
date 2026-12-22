import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


class PageMotionAndAccessibilityTests(unittest.TestCase):
    def test_every_animated_stylesheet_honors_reduced_motion(self):
        for path in sorted((ROOT / "app/static/css").glob("*.css")):
            styles = path.read_text(encoding="utf-8")
            if "transition:" in styles or "animation:" in styles:
                self.assertIn(
                    "prefers-reduced-motion",
                    styles,
                    f"{path.name} animates without a reduced-motion rule",
                )

    def test_page_specific_motion_is_wired_to_templates(self):
        finder_template = read("app/templates/emergencyfinder.html")
        self.assertIn('style="--facility-index: {{ loop.index0 }}"', finder_template)
        finder_styles = read("app/static/css/emergency-finder.css")
        for token in ("@keyframes facility-in", "--facility-index", "prefers-reduced-motion"):
            self.assertIn(token, finder_styles)

        map_styles = read("app/static/css/map.css")
        self.assertIn("@keyframes detail-content-in", map_styles)
        map_reduced = map_styles[map_styles.find("@media (prefers-reduced-motion: reduce)"):]
        self.assertIn(".detail-content", map_reduced[:500])

        auth_styles = read("app/static/css/auth.css")
        self.assertIn("@keyframes auth-card-in", auth_styles)
        auth_reduced = auth_styles[auth_styles.rfind("@media (prefers-reduced-motion: reduce)"):]
        self.assertIn(".login-card", auth_reduced)
        self.assertIn("animation: none", auth_reduced)

    def test_lucide_icon_selectors_cover_replaced_svg_tags(self):
        checks = {
            "app/static/css/first_aid.css": (
                ".search-box > i,\n.search-box > svg {",
                ".icon-badge i,\n.icon-badge svg {",
                ".scope-icon i,\n.scope-icon svg {",
            ),
            "app/static/css/prescription-checker.css": (
                ".consult-advisory i,\n.consult-advisory svg {",
            ),
        }
        for path, tokens in checks.items():
            styles = read(path)
            for token in tokens:
                self.assertIn(token, styles)

    def test_base_focus_visible_and_reduced_motion_baselines(self):
        base_css = read("app/static/css/base.css")
        for token in (
            ":focus-visible",
            "prefers-reduced-motion: reduce",
            "animation-duration: 0.01ms",
            "transition-duration: 0.01ms",
        ):
            self.assertIn(token, base_css)


if __name__ == "__main__":
    unittest.main()
