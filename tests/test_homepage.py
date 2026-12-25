import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


class HomepageMediBotCardTests(unittest.TestCase):
    def test_homepage_feature_links_only_advertise_delivered_features(self):
        homepage = read("app/templates/homepage.html")
        self.assertIn(
            "{{ url_for('emergency.emergency_qr') }}\" class=\"feature-card\">",
            homepage,
        )
        self.assertIn("Emergency QR", homepage)
        self.assertNotIn("Smart Reminders", homepage)

    def test_homepage_medibot_card_opens_the_shared_chat(self):
        homepage = read("app/templates/homepage.html")
        self.assertIn(
            '<button\n'
            '            type="button"\n'
            '            class="feature-card"\n'
            '            data-medibot-open\n'
            '            aria-controls="medibotPanel"\n'
            '          >',
            homepage,
        )
        self.assertIn("MediBot Assistant", homepage)

        script = read("app/static/js/medibot.js")
        self.assertIn('querySelectorAll("[data-medibot-open]")', script)
        self.assertIn("setOpen(true);", script)

        styles = read("app/static/css/homepage.css")
        for token in (
            "button.feature-card {",
            "button.feature-card:hover",
            "button.feature-card:active",
        ):
            self.assertIn(token, styles)

    def test_shared_header_and_homepage_only_promote_find_care(self):
        header = read("app/templates/partials/site_header.html")
        homepage = read("app/templates/homepage.html")

        self.assertIn('href="/find-care"', header)
        self.assertIn("url_for('map.find_care')", homepage)
        self.assertNotIn("url_for('emergency.emergency_finder')", homepage)
        self.assertIn("<span>Find Care</span>", homepage)
        for source in (header, homepage):
            with self.subTest(source=source[:40]):
                self.assertNotIn("url_for('hospital.profile')", source)


if __name__ == "__main__":
    unittest.main()
