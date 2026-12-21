import datetime
import unittest
from pathlib import Path
from unittest.mock import Mock

from flask import Flask

from app.extensions import csrf, limiter
from app.models.notification_model import NotificationModel
from app.routes.notification_routes import NotificationRoutes


ROOT_PATH = Path(__file__).resolve().parents[1]
CREATED_AT = datetime.datetime(2026, 12, 18, 9, 30)
READ_AT = datetime.datetime(2026, 12, 18, 9, 45)


def notification_row(**overrides):
    row = {
        "id": 1,
        "group_code": "VAULT-02",
        "category": "direct",
        "status": "Completed",
        "message": "A health vault record was updated.",
        "link": "/vault",
        "created_at": CREATED_AT,
        "read_at": None,
    }
    row.update(overrides)
    return row


def create_notification_app(csrf_enabled=False):
    app = Flask(
        "medilink-notification-tests",
        template_folder=str(ROOT_PATH / "app" / "templates"),
        static_folder=str(ROOT_PATH / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = csrf_enabled
    app.config["RATELIMIT_ENABLED"] = False
    csrf.init_app(app)
    limiter.init_app(app)

    model = Mock(spec=NotificationModel)
    model.serialize.side_effect = NotificationModel.serialize

    routes = NotificationRoutes()
    routes.controller.notification_model = model
    routes.register()
    app.register_blueprint(routes.bp)
    return app, routes.controller, model


def login(client, user_id=7):
    with client.session_transaction() as current_session:
        current_session["user_id"] = user_id


class NotificationTestCase(unittest.TestCase):
    def setUp(self):
        self.app, self.controller, self.model = create_notification_app()
        self.client = self.app.test_client()

    def test_notification_api_requires_login(self):
        self.assertEqual(self.client.get("/api/notifications").status_code, 401)
        self.assertEqual(
            self.client.post("/api/notifications/9/read").status_code, 401
        )
        self.assertEqual(
            self.client.post("/api/notifications/read-all").status_code, 401
        )
        self.model.list_for_user.assert_not_called()
        self.model.mark_read.assert_not_called()
        self.model.mark_all_read.assert_not_called()

    def test_list_returns_notifications_with_unread_counts(self):
        login(self.client)
        self.model.list_for_user.return_value = [
            notification_row(id=1, category="direct"),
            notification_row(id=2, category="watching", read_at=READ_AT),
            notification_row(
                id=3,
                group_code="RX-01",
                category="watching",
                status="Action needed",
                link="/prescriptions",
            ),
        ]

        response = self.client.get("/api/notifications")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.model.seed_demo_if_empty.assert_called_once_with(7)
        self.model.list_for_user.assert_called_once_with(7)
        self.assertEqual(payload["unread"], 2)
        self.assertEqual(payload["counts"], {"direct": 1, "watching": 1})
        self.assertEqual(len(payload["notifications"]), 3)
        self.assertEqual(
            payload["notifications"][1]["created_at"],
            CREATED_AT.isoformat(),
        )
        self.assertTrue(payload["notifications"][1]["is_read"])

    def test_list_filters_by_known_category_only(self):
        login(self.client)
        self.model.list_for_user.return_value = [
            notification_row(id=1, category="direct"),
            notification_row(id=2, category="watching"),
        ]

        filtered = self.client.get("/api/notifications?category=DIRECT")
        ignored = self.client.get("/api/notifications?category=unknown")

        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(
            [item["id"] for item in filtered.get_json()["notifications"]], [1]
        )
        self.assertEqual(filtered.get_json()["unread"], 2)
        self.assertEqual(ignored.status_code, 200)
        self.assertEqual(
            [item["id"] for item in ignored.get_json()["notifications"]], [1, 2]
        )

    def test_mark_read_is_scoped_to_current_user(self):
        login(self.client, user_id=11)
        self.model.list_for_user.return_value = [
            notification_row(id=9, read_at=READ_AT)
        ]

        response = self.client.post("/api/notifications/9/read")

        self.assertEqual(response.status_code, 200)
        self.model.mark_read.assert_called_once_with(9, 11)
        payload = response.get_json()
        self.assertEqual(payload["unread"], 0)
        self.assertEqual(payload["counts"], {"direct": 0, "watching": 0})
        self.assertTrue(payload["notifications"][0]["is_read"])

    def test_mark_all_read_updates_unread_summary(self):
        login(self.client, user_id=11)
        self.model.list_for_user.return_value = []
        self.model.mark_all_read.return_value = None

        response = self.client.post("/api/notifications/read-all")

        self.assertEqual(response.status_code, 200)
        self.model.mark_all_read.assert_called_once_with(11)
        self.assertEqual(response.get_json()["unread"], 0)
        self.assertEqual(response.get_json()["notifications"], [])

    def test_create_notification_requires_login(self):
        response = self.client.post(
            "/api/notifications/test",
            json={"message": "Please log in first."},
        )

        self.assertEqual(response.status_code, 401)
        self.model.create.assert_not_called()

    def test_create_notification_applies_defaults(self):
        login(self.client)
        self.model.list_for_user.return_value = [notification_row(id=10)]

        response = self.client.post(
            "/api/notifications/test",
            json={"message": "Medication reminder"},
        )

        self.assertEqual(response.status_code, 201)
        self.model.create.assert_called_once_with(
            7,
            group_code="ML-01",
            category="direct",
            status="In progress",
            message="Medication reminder",
            link="/dashboard",
        )
        self.assertEqual(response.get_json()["unread"], 1)

    def test_create_notification_uses_bounded_custom_values(self):
        login(self.client)
        self.model.list_for_user.return_value = []

        response = self.client.post(
            "/api/notifications/test",
            data={
                "group_code": "RX-01",
                "category": "watching",
                "status": "Action needed",
                "message": "  Review your prescription records.  ",
                "link": "/prescriptions?filter=active",
            },
        )

        self.assertEqual(response.status_code, 201)
        self.model.create.assert_called_once_with(
            7,
            group_code="RX-01",
            category="watching",
            status="Action needed",
            message="Review your prescription records.",
            link="/prescriptions?filter=active",
        )

    def test_create_notification_sanitizes_category_and_link(self):
        login(self.client)
        self.model.list_for_user.return_value = []

        response = self.client.post(
            "/api/notifications/test",
            json={
                "category": "unexpected",
                "message": "Open a safe page.",
                "link": "https://evil.example/phish",
            },
        )

        self.assertEqual(response.status_code, 201)
        self.model.create.assert_called_once_with(
            7,
            group_code="ML-01",
            category="direct",
            status="In progress",
            message="Open a safe page.",
            link="",
        )

        self.model.create.reset_mock()
        self.client.post(
            "/api/notifications/test",
            json={"message": "Protocol-relative link.", "link": "//evil.example"},
        )
        self.assertEqual(self.model.create.call_args.kwargs["link"], "")

    def test_clear_endpoints_require_login(self):
        self.assertEqual(
            self.client.post("/api/notifications/9/clear").status_code, 401
        )
        self.assertEqual(
            self.client.post("/api/notifications/clear-all").status_code, 401
        )
        self.model.clear.assert_not_called()
        self.model.clear_all.assert_not_called()

    def test_clear_notification_removes_one_item_for_current_user(self):
        login(self.client, user_id=11)
        self.model.list_for_user.return_value = [
            notification_row(id=10, message="Still here.")
        ]

        response = self.client.post("/api/notifications/9/clear")

        self.assertEqual(response.status_code, 200)
        self.model.clear.assert_called_once_with(9, 11)
        payload = response.get_json()
        self.assertEqual(
            [item["id"] for item in payload["notifications"]], [10]
        )
        self.assertEqual(payload["unread"], 1)

    def test_clear_all_notifications_returns_empty_state(self):
        login(self.client, user_id=11)
        self.model.list_for_user.return_value = []

        response = self.client.post("/api/notifications/clear-all")

        self.assertEqual(response.status_code, 200)
        self.model.clear_all.assert_called_once_with(11)
        payload = response.get_json()
        self.assertEqual(payload["notifications"], [])
        self.assertEqual(payload["unread"], 0)
        self.assertEqual(payload["counts"], {"direct": 0, "watching": 0})


class NotificationAssetTests(unittest.TestCase):
    def setUp(self):
        self.template = (
            ROOT_PATH / "app" / "templates" / "partials" / "notification_center.html"
        ).read_text(encoding="utf-8")
        self.script = (
            ROOT_PATH / "app" / "static" / "js" / "notifications.js"
        ).read_text(encoding="utf-8")
        self.styles = (
            ROOT_PATH / "app" / "static" / "css" / "notifications.css"
        ).read_text(encoding="utf-8")

    def test_markup_has_badge_and_clear_all_controls(self):
        for marker in (
            'id="notificationBadge"',
            'id="notificationReadAll"',
            'id="notificationClearAll"',
            "Mark all as read",
            "Clear all",
            'data-lucide="trash-2"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.template)

    def test_client_clears_single_and_all_notifications(self):
        for marker in (
            'var CLEAR_ALL_URL = "/api/notifications/clear-all";',
            "function clearNotification(id)",
            "function clearAllNotifications()",
            "optimisticRemove([id], false)",
            "optimisticRemove([], true)",
            '+ "/clear"',
            "clearAll.addEventListener(\"click\", clearAllNotifications)",
            'el("button", "notification-clear")',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.script)

    def test_styles_cover_clear_actions(self):
        for marker in (
            ".notification-panel-actions",
            ".notification-clear-all",
            ".notification-clear",
            ".notification-clear:hover",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.styles)

    def test_markup_has_accessible_alert_banner_region(self):
        for marker in (
            'id="notificationBannerRegion"',
            'class="notification-banner-region"',
            'role="region"',
            'aria-label="New alert banners"',
            'aria-live="assertive"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.template)

    def test_client_shows_clickable_dismissible_banners(self):
        for marker in (
            "function showBanner(item)",
            "function dismissBanner(banner)",
            "notification-banner-main",
            "notification-banner-close",
            "showDeviceAlert(item);",
            "showBanner(item);",
            "markRead(item.id, { silent: true })",
            "window.location.href = link",
            "}, 8000);",
            "bannerRegion.firstElementChild",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.script)

    def test_styles_cover_alert_banners_and_responsive_rules(self):
        for marker in (
            ".notification-banner-region",
            ".notification-banner {",
            ".notification-banner-main",
            ".notification-banner-close",
            "@keyframes notification-banner-in",
            "    .notification-banner-region {",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.styles)

        reduced = self.styles.split("prefers-reduced-motion: reduce", 1)[1]
        self.assertIn(".notification-banner", reduced)

    def test_clicking_notifications_opens_related_page(self):
        for marker in (
            'card.setAttribute("role", "link")',
            'card.setAttribute("tabindex", "0")',
            'event.key === "Enter" || event.key === " "',
            'el("a", "notification-open")',
            "window.location.href = link",
            "desktopAlert.onclick = function (event)",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.script)

    def test_client_rejects_external_notification_links(self):
        self.assertIn(
            'value.charAt(0) === "/" && value.charAt(1) !== "/"',
            self.script,
        )


if __name__ == "__main__":
    unittest.main()
