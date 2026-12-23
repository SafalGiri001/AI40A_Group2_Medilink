import unittest
from pathlib import Path

from flask import Blueprint, Flask, render_template
from jinja2 import ChoiceLoader, DictLoader

from app.extensions import csrf, limiter


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_DIR = ROOT / "app" / "templates"
STATIC_DIR = ROOT / "app" / "static"

LAYOUT_OVERRIDE_TEMPLATE = """
{% extends "base.html" %}
{% block layout %}<main id="custom-layout">Custom layout</main>{% endblock %}
{% block scripts %}<script src="/static/js/custom-test.js"></script>{% endblock %}
"""


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)
    for rule, endpoint in routes:
        bp.add_url_rule(rule, endpoint, lambda: "")
    return bp


def create_widget_app():
    app = Flask(
        "medilink-medibot-widget-tests",
        template_folder=str(TEMPLATE_DIR),
        static_folder=str(STATIC_DIR),
    )
    app.jinja_loader = ChoiceLoader(
        [
            app.jinja_loader,
            DictLoader({"widget_test_page.html": LAYOUT_OVERRIDE_TEMPLATE}),
        ]
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["RATELIMIT_ENABLED"] = False
    csrf.init_app(app)
    limiter.init_app(app)

    @app.context_processor
    def inject_current_year():
        return {"current_year": 2026}

    app.register_blueprint(
        _stub_blueprint(
            "pages",
            [
                ("/", "home"),
                ("/about", "about"),
                ("/contact", "contact"),
                ("/privacy-policy", "privacy"),
                ("/terms-of-use", "terms"),
                ("/first-aid", "first_aid"),
            ],
        )
    )
    app.register_blueprint(_stub_blueprint("doctors", [("/doctors", "search")]))
    app.register_blueprint(
        _stub_blueprint(
            "map",
            [("/map", "facility_map"), ("/hospitalsearch", "hospital_search")],
        )
    )
    app.register_blueprint(_stub_blueprint("profile", [("/profile", "profile")]))
    app.register_blueprint(
        _stub_blueprint(
            "emergency",
            [
                ("/emergency-contact", "emergency_contact"),
                ("/emergency-support", "emergency_support"),
                ("/emergency-qr", "emergency_qr"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "auth",
            [("/login", "login"), ("/signup", "signup"), ("/logout", "logout")],
        )
    )

    @app.route("/widget-test")
    def widget_test_page():
        return render_template("widget_test_page.html")

    return app


class MediBotWidgetMarkupTests(unittest.TestCase):
    def setUp(self):
        self.app = create_widget_app()
        self.client = self.app.test_client()

    def widget_html(self):
        response = self.client.get("/widget-test")
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def test_widget_survives_a_page_that_overrides_layout_and_scripts(self):
        html = self.widget_html()

        self.assertIn("css/medibot.css", html)
        self.assertIn('id="medibot"', html)
        self.assertIn("js/medibot.js", html)
        self.assertIn("custom-test.js", html)

        layout_index = html.index('id="custom-layout"')
        widget_index = html.index('id="medibot"')
        custom_script_index = html.index("custom-test.js")
        self.assertLess(layout_index, widget_index)
        self.assertLess(widget_index, custom_script_index)

    def test_widget_renders_accessible_chat_controls(self):
        html = self.widget_html()

        self.assertIn('id="medibotLauncher"', html)
        self.assertIn('aria-controls="medibotPanel"', html)
        self.assertIn('aria-expanded="false"', html)
        self.assertIn('aria-label="Open MediBot assistant"', html)
        self.assertIn('id="medibotPanel"', html)
        self.assertIn("hidden", html)
        self.assertIn('aria-labelledby="medibotTitle"', html)
        self.assertIn('role="log"', html)
        self.assertIn('aria-live="polite"', html)
        self.assertIn('id="medibotClose"', html)
        self.assertIn('id="medibotMessages"', html)
        self.assertIn('id="medibotForm"', html)
        self.assertIn('id="medibotInput"', html)
        self.assertIn('maxlength="1000"', html)
        self.assertIn('id="medibotSend"', html)

    def test_widget_shows_disclaimer_emergency_link_and_csrf_token(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 7

        html = self.widget_html()

        self.assertIn('data-user-key="7"', html)
        self.assertIn("not a medical diagnosis", html)
        self.assertIn("Always consult a qualified healthcare professional.", html)
        self.assertIn('href="/emergency-support"', html)
        self.assertIn("Emergency Support", html)
        self.assertIn('id="medibotCsrfToken"', html)
        self.assertIn('name="csrf_token"', html)

    def test_guest_chat_is_scoped_to_guest(self):
        html = self.widget_html()

        self.assertIn('data-user-key="guest"', html)

    def test_base_includes_widget_once_outside_overridable_blocks(self):
        base = (TEMPLATE_DIR / "base.html").read_text(encoding="utf-8")

        self.assertEqual(base.count("css/medibot.css"), 1)
        self.assertEqual(base.count("js/medibot.js"), 1)
        self.assertEqual(base.count("partials/medibot_widget.html"), 1)
        self.assertRegex(
            base,
            r"{% if show_medibot %}\s*\n\s*{% include \"partials/medibot_widget\.html\" %}\s*\n\s*{% endif %}",
        )
        self.assertLess(
            base.index('{% include "partials/site_footer.html" %}'),
            base.index("partials/medibot_widget.html"),
        )
        self.assertLess(
            base.index("partials/medibot_widget.html"),
            base.index("js/medibot.js"),
        )


class MediBotWidgetAssetTests(unittest.TestCase):
    def test_javascript_calls_the_chat_endpoint_and_clears_session_history(self):
        script = (STATIC_DIR / "js" / "medibot.js").read_text(encoding="utf-8")

        self.assertIn('fetch("/api/medibot/chat"', script)
        self.assertIn('method: "POST"', script)
        self.assertIn('"X-CSRFToken"', script)
        self.assertIn("sessionStorage", script)
        self.assertIn("medilink.medibot.history", script)
        self.assertIn("MAX_STORED_MESSAGES", script)
        self.assertIn("MAX_CONTEXT_MESSAGES", script)
        self.assertIn("history: context", script)
        self.assertIn("removeItem", script)
        self.assertIn('form[action*="/logout"]', script)
        self.assertIn('event.key === "Escape"', script)
        self.assertIn("textContent", script)
        self.assertIn("renderMessageContent", script)
        self.assertIn("medibot-message-list", script)
        self.assertNotIn("innerHTML", script)
        self.assertNotIn("localStorage", script)

    def test_javascript_links_emergency_numbers_with_tel_uri(self):
        script = (STATIC_DIR / "js" / "medibot.js").read_text(encoding="utf-8")

        for number in (
            "102",
            "1115",
            "1166",
            "1142",
            "4228094",
            "4221119",
            "4412505",
            "4411550",
            "4288485",
        ):
            self.assertIn(f'"{number}"', script)
        self.assertIn("EMERGENCY_PHONE_PATTERN", script)
        self.assertIn("appendPhoneLinks", script)
        self.assertIn('anchor.href = "tel:" + number', script)
        self.assertIn('anchor.className = "medibot-phone-link"', script)
        self.assertIn('anchor.setAttribute("aria-label", "Call " + number)', script)

    def test_javascript_rejects_external_links_and_renders_error_states(self):
        script = (STATIC_DIR / "js" / "medibot.js").read_text(encoding="utf-8")

        self.assertIn('link.url.startsWith("/")', script)
        self.assertIn('link.url.startsWith("//")', script)
        self.assertIn("UNAVAILABLE_REPLY", script)
        self.assertIn("medibot-message-error", script)
        self.assertIn("medibot-message-emergency", script)
        self.assertIn("medibot-typing", script)

    def test_stylesheet_supports_responsive_and_reduced_motion_use(self):
        styles = (STATIC_DIR / "css" / "medibot.css").read_text(encoding="utf-8")

        self.assertIn(".medibot-panel[hidden]", styles)
        self.assertIn("@media (max-width: 560px)", styles)
        self.assertIn("@media (prefers-reduced-motion: reduce)", styles)
        self.assertIn(".medibot-message-error", styles)
        self.assertIn(".medibot-message-emergency", styles)
        self.assertIn(".medibot-message-list", styles)
        self.assertIn(".medibot-phone-link", styles)
        self.assertIn(":focus-visible", styles)


if __name__ == "__main__":
    unittest.main()
