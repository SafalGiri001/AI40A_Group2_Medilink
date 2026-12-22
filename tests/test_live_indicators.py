import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


class LiveIndicatorTests(unittest.TestCase):
    def test_map_page_has_live_status_summary_and_card_badges(self):
        template = read("app/templates/map.html")
        for token in (
            'id="mapLiveStatus"',
            'id="mapLiveSummary"',
            'id="mapLiveUpdated"',
            "live-pulse",
        ):
            self.assertIn(token, template)
        script = read("app/static/js/map.js")
        for token in (
            "function updateLiveStatus(filtered)",
            "facility.openNow === true",
            "shown open now",
            "Open now",
            "Closed now",
            "Checked at ${nepalTimeLabel()} NPT",
            "Asia/Kathmandu",
            "detail-live-status",
            "facility-status",
        ):
            self.assertIn(token, script)
        styles = read("app/static/css/map.css")
        for token in (
            ".live-status-bar",
            ".detail-live-status",
            ".facility-status",
            "prefers-reduced-motion",
        ):
            self.assertIn(token, styles)

    def test_base_has_shared_live_dot_and_reduced_motion(self):
        base_css = read("app/static/css/base.css")
        for token in (
            ".live-dot.is-open",
            ".live-dot.is-closed",
            ".live-pulse::before",
            "@keyframes live-pulse-ring",
        ):
            self.assertIn(token, base_css)
        reduced = base_css[base_css.rfind("@media (prefers-reduced-motion: reduce)"):]
        self.assertIn(".live-pulse::before", reduced)

    def test_emergency_pages_render_live_status_regions(self):
        for template_path in (
            "app/templates/emergency-contact.html",
            "app/templates/emergency-support.html",
        ):
            template = read(template_path)
            for token in (
                'id="emergencyLive"',
                'id="emergencyLiveSummary"',
                'id="emergencyLiveTime"',
                "Live emergency status",
            ):
                self.assertIn(token, template)
        script = read("app/static/js/emergency-contact.js")
        for token in (
            "function isTraumaOpen(item)",
            "function updateLiveStatus()",
            "open now",
            "Open now",
            "Closed now",
            "Asia/Kathmandu",
            "ec-live",
        ):
            self.assertIn(token, script)
        styles = read("app/static/css/emergency-contact.css")
        for token in (
            ".emergency-live",
            ".ec-live.is-open",
            ".ec-live.is-closed",
            "prefers-reduced-motion",
        ):
            self.assertIn(token, styles)


if __name__ == "__main__":
    unittest.main()
