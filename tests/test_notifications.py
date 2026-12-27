import datetime
import json
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

from flask import Blueprint, Flask, request
from flask_wtf.csrf import generate_csrf

from app import NOTIFICATION_EVENTS, create_action_notification
from app.extensions import csrf, limiter
from app.models.notification_model import DEMO_NOTIFICATIONS, NotificationModel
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
    app.testing = True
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

    def test_create_notification_is_unavailable_outside_development(self):
        login(self.client)
        self.app.testing = False
        self.app.debug = False

        with patch("app.controllers.notification_controller.config.FLASK_DEBUG", False):
            response = self.client.post(
                "/api/notifications/test",
                json={"message": "Should not be created."},
            )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json(), {"error": "Not found."})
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


class NotificationModelTests(unittest.TestCase):
    def test_serialize_handles_timestamps_and_defaults(self):
        unread = NotificationModel.serialize(
            {"id": 5, "created_at": CREATED_AT, "read_at": None}
        )
        read = NotificationModel.serialize(
            {
                "id": "6",
                "group_code": "RX-01",
                "category": "watching",
                "status": "Action needed",
                "message": "Check prescription.",
                "link": "/prescriptions",
                "created_at": None,
                "read_at": READ_AT,
            }
        )

        self.assertEqual(
            unread,
            {
                "id": 5,
                "group_code": "ML-01",
                "category": "direct",
                "status": "In progress",
                "message": "",
                "link": "",
                "created_at": CREATED_AT.isoformat(),
                "read_at": None,
                "is_read": False,
            },
        )
        self.assertEqual(read["id"], 6)
        self.assertEqual(read["group_code"], "RX-01")
        self.assertIsNone(read["created_at"])
        self.assertEqual(read["read_at"], READ_AT.isoformat())
        self.assertTrue(read["is_read"])

    def test_list_for_user_orders_by_newest_and_limits(self):
        db = Mock()
        db.fetch_all.return_value = [{"id": 1}]
        with patch("app.models.notification_model.Database", return_value=db):
            rows = NotificationModel().list_for_user(7, limit=25)

        self.assertEqual(rows, [{"id": 1}])
        query, params = db.fetch_all.call_args.args
        self.assertIn("created_at <= NOW()", query)
        self.assertIn("ORDER BY created_at DESC, id DESC", query)
        self.assertIn("LIMIT %s", query)
        self.assertEqual(params, (7, 25))
        db.close.assert_called_once_with()

    def test_count_all_returns_an_integer(self):
        db = Mock()
        db.fetch_one.return_value = {"total": "4"}
        with patch("app.models.notification_model.Database", return_value=db):
            total = NotificationModel().count_all(7)

        self.assertEqual(total, 4)
        db.fetch_one.assert_called_once()
        query, params = db.fetch_one.call_args.args
        self.assertIn("WHERE user_id = %s", query)
        self.assertIn("created_at <= NOW()", query)
        self.assertEqual(params, (7,))
        db.close.assert_called_once_with()

    def test_create_normalizes_and_truncates_values(self):
        db = Mock()
        with patch("app.models.notification_model.Database", return_value=db):
            NotificationModel().create(
                7,
                group_code="G" * 40,
                category="invalid",
                status="S" * 50,
                message="M" * 600,
                link="/" + "x" * 300,
            )

        query, params = db.execute.call_args.args
        self.assertIn("INSERT INTO notifications", query)
        self.assertEqual(params[0], 7)
        self.assertEqual(len(params[1]), 30)
        self.assertEqual(params[2], "direct")
        self.assertEqual(len(params[3]), 40)
        self.assertEqual(len(params[4]), 500)
        self.assertEqual(len(params[5]), 255)
        db.close.assert_called_once_with()

    def test_replace_calendar_event_replaces_and_schedules_rows(self):
        db = MagicMock()
        db.transaction.return_value.__enter__.return_value = db
        due_at = datetime.datetime(2026, 12, 25, 8, 30)
        with patch("app.models.notification_model.Database", return_value=db):
            NotificationModel().replace_calendar_event(
                7,
                12,
                [
                    {
                        "status": "Scheduled",
                        "message": "Blood test is scheduled for 25 Dec 2026.",
                        "created_at": None,
                    },
                    {
                        "status": "Reminder",
                        "message": "Reminder: Blood test is on 25 Dec 2026.",
                        "created_at": due_at,
                    },
                ],
            )

        db.transaction.assert_called_once_with()
        self.assertEqual(db.execute.call_count, 3)
        delete_query, delete_params = db.execute.call_args_list[0].args
        self.assertIn("DELETE FROM notifications", delete_query)
        self.assertEqual(delete_params, (7, "CAL-12"))
        first_query, first_params = db.execute.call_args_list[1].args
        self.assertIn("INSERT INTO notifications", first_query)
        self.assertEqual(first_params, (
            7,
            "CAL-12",
            "direct",
            "Scheduled",
            "Blood test is scheduled for 25 Dec 2026.",
            "/calendar",
        ))
        second_query, second_params = db.execute.call_args_list[2].args
        self.assertIn("created_at", second_query)
        self.assertEqual(second_params[1], "CAL-12")
        self.assertEqual(second_params[3], "Reminder")
        self.assertEqual(second_params[-1], due_at)
        db.close.assert_called_once_with()

    def test_replace_calendar_event_with_no_items_only_clears(self):
        db = MagicMock()
        db.transaction.return_value.__enter__.return_value = db
        with patch("app.models.notification_model.Database", return_value=db):
            NotificationModel().replace_calendar_event(7, 12, [])

        self.assertEqual(db.execute.call_count, 1)
        query, params = db.execute.call_args.args
        self.assertIn("DELETE FROM notifications", query)
        self.assertEqual(params, (7, "CAL-12"))
        db.close.assert_called_once_with()

    def test_create_uses_fallbacks_for_blank_fields(self):
        db = Mock()
        with patch("app.models.notification_model.Database", return_value=db):
            NotificationModel().create(
                7, group_code="", status="", message="", link=""
            )

        _, params = db.execute.call_args.args
        self.assertEqual(params[1], "ML-01")
        self.assertEqual(params[2], "direct")
        self.assertEqual(params[3], "In progress")
        self.assertEqual(params[4], "You have a new MediLink update.")
        self.assertEqual(params[5], "")

    def test_mark_read_and_mark_all_read_scope_to_user(self):
        db = Mock()
        with patch("app.models.notification_model.Database", return_value=db):
            model = NotificationModel()
            model.mark_read(9, 7)
            model.mark_all_read(7)

        first_query, first_params = db.execute.call_args_list[0].args
        second_query, second_params = db.execute.call_args_list[1].args
        self.assertIn("WHERE id = %s AND user_id = %s", first_query)
        self.assertEqual(first_params, (9, 7))
        self.assertIn("WHERE user_id = %s AND read_at IS NULL", second_query)
        self.assertIn("created_at <= NOW()", second_query)
        self.assertEqual(second_params, (7,))
        self.assertEqual(db.close.call_count, 2)

    def test_clear_and_clear_all_scope_to_user(self):
        db = Mock()
        with patch("app.models.notification_model.Database", return_value=db):
            model = NotificationModel()
            model.clear(9, 7)
            model.clear_all(7)

        first_query, first_params = db.execute.call_args_list[0].args
        second_query, second_params = db.execute.call_args_list[1].args
        self.assertIn("DELETE FROM notifications", first_query)
        self.assertIn("WHERE id = %s AND user_id = %s", first_query)
        self.assertEqual(first_params, (9, 7))
        self.assertIn("DELETE FROM notifications WHERE user_id = %s", second_query)
        self.assertEqual(second_params, (7,))
        self.assertEqual(db.close.call_count, 2)

    def test_seed_demo_if_empty_skips_existing_notifications(self):
        db = MagicMock()
        db.transaction.return_value.__enter__.return_value = db
        db.fetch_one.side_effect = [{"id": 7}, {"total": 3}]
        with patch("app.models.notification_model.Database", return_value=db):
            seeded = NotificationModel().seed_demo_if_empty(7)

        self.assertFalse(seeded)
        db.execute.assert_not_called()
        db.close.assert_called_once_with()

    def test_seed_demo_if_empty_inserts_demo_rows(self):
        db = MagicMock()
        db.transaction.return_value.__enter__.return_value = db
        db.fetch_one.side_effect = [{"id": 7}, {"total": 0}]
        with patch("app.models.notification_model.Database", return_value=db):
            seeded = NotificationModel().seed_demo_if_empty(7)

        self.assertTrue(seeded)
        self.assertEqual(db.execute.call_count, len(DEMO_NOTIFICATIONS))
        query, params = db.execute.call_args_list[0].args
        self.assertIn("INTERVAL %s MINUTE", query)
        self.assertEqual(params[0], 7)
        self.assertEqual(params[1], DEMO_NOTIFICATIONS[0]["group_code"])
        self.assertEqual(params[2], DEMO_NOTIFICATIONS[0]["category"])
        self.assertEqual(params[6], DEMO_NOTIFICATIONS[0]["minutes_ago"])
        db.close.assert_called_once_with()


class NotificationActionHookTests(unittest.TestCase):
    def create_app(self):
        app = Flask("medilink-action-hook-tests")
        app.secret_key = "test-secret"
        app.config["WTF_CSRF_ENABLED"] = False
        app.after_request(create_action_notification)
        actions = Blueprint("profile", __name__)

        @actions.route("/profile", methods=["GET", "POST"])
        def profile():
            return "ok", 400 if request.args.get("fail") == "1" else 200

        @actions.route("/unmapped", methods=["POST"])
        def unmapped():
            return "ok"

        app.register_blueprint(actions)
        return app

    def test_successful_mapped_post_creates_notification(self):
        app = self.create_app()
        client = app.test_client()
        login(client, user_id=7)
        with patch("app.models.notification_model.NotificationModel") as model_cls:
            response = client.post("/profile")

        self.assertEqual(response.status_code, 200)
        model_cls.return_value.create.assert_called_once_with(
            7, **NOTIFICATION_EVENTS[("profile.profile", "POST")]
        )

    def test_get_requests_do_not_create_notifications(self):
        app = self.create_app()
        client = app.test_client()
        login(client, user_id=7)
        with patch("app.models.notification_model.NotificationModel") as model_cls:
            response = client.get("/profile")

        self.assertEqual(response.status_code, 200)
        model_cls.assert_not_called()

    def test_failed_posts_do_not_create_notifications(self):
        app = self.create_app()
        client = app.test_client()
        login(client, user_id=7)
        with patch("app.models.notification_model.NotificationModel") as model_cls:
            response = client.post("/profile?fail=1")

        self.assertEqual(response.status_code, 400)
        model_cls.assert_not_called()

    def test_logged_out_posts_do_not_create_notifications(self):
        app = self.create_app()
        client = app.test_client()
        with patch("app.models.notification_model.NotificationModel") as model_cls:
            response = client.post("/profile")

        self.assertEqual(response.status_code, 200)
        model_cls.assert_not_called()

    def test_unmapped_endpoints_do_not_create_notifications(self):
        app = self.create_app()
        client = app.test_client()
        login(client, user_id=7)
        with patch("app.models.notification_model.NotificationModel") as model_cls:
            response = client.post("/unmapped")

        self.assertEqual(response.status_code, 200)
        model_cls.assert_not_called()

    def test_notification_failure_does_not_break_action_response(self):
        app = self.create_app()
        client = app.test_client()
        login(client, user_id=7)
        with patch("app.models.notification_model.NotificationModel") as model_cls:
            model_cls.return_value.create.side_effect = RuntimeError("database down")
            with self.assertLogs(app.logger, level="ERROR") as logs:
                response = client.post("/profile")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Could not save action notification.", "\n".join(logs.output))


class NotificationCsrfTests(unittest.TestCase):
    def create_csrf_app(self):
        app, controller, model = create_notification_app(csrf_enabled=True)
        model.list_for_user.return_value = []
        app.add_url_rule("/csrf-token", "csrf_token", lambda: generate_csrf())
        return app, controller, model

    def test_notification_posts_require_csrf_token(self):
        app, _, model = self.create_csrf_app()
        client = app.test_client()
        login(client, user_id=7)

        response = client.post(
            "/api/notifications/test", json={"message": "CSRF check"}
        )

        self.assertEqual(response.status_code, 400)
        model.create.assert_not_called()

    def test_notification_posts_reject_invalid_csrf_token(self):
        app, _, model = self.create_csrf_app()
        client = app.test_client()
        login(client, user_id=7)

        response = client.post(
            "/api/notifications/test",
            json={"message": "CSRF check"},
            headers={"X-CSRFToken": "not-the-real-token"},
        )

        self.assertEqual(response.status_code, 400)
        model.create.assert_not_called()

    def test_notification_posts_accept_header_csrf_token(self):
        app, _, model = self.create_csrf_app()
        client = app.test_client()
        login(client, user_id=7)
        token = client.get("/csrf-token").get_data(as_text=True)

        response = client.post(
            "/api/notifications/test",
            json={"message": "CSRF check"},
            headers={"X-CSRFToken": token},
        )

        self.assertEqual(response.status_code, 201)
        model.create.assert_called_once_with(
            7,
            group_code="ML-01",
            category="direct",
            status="In progress",
            message="CSRF check",
            link="/dashboard",
        )

    def test_notification_posts_accept_form_csrf_token(self):
        app, _, model = self.create_csrf_app()
        client = app.test_client()
        login(client, user_id=7)
        token = client.get("/csrf-token").get_data(as_text=True)

        response = client.post(
            "/api/notifications/test",
            data={"message": "Form CSRF check", "csrf_token": token},
        )

        self.assertEqual(response.status_code, 201)
        model.create.assert_called_once_with(
            7,
            group_code="ML-01",
            category="direct",
            status="In progress",
            message="Form CSRF check",
            link="/dashboard",
        )

    def test_notification_get_requests_do_not_require_csrf_token(self):
        app, _, _ = self.create_csrf_app()
        client = app.test_client()
        login(client, user_id=7)

        response = client.get("/api/notifications")

        self.assertEqual(response.status_code, 200)


class NotificationStreamTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller, self.model = create_notification_app()
        self.client = self.app.test_client()

    def test_stream_requires_login(self):
        response = self.client.get("/api/notifications/stream")

        self.assertEqual(response.status_code, 401)
        self.model.seed_demo_if_empty.assert_not_called()

    def test_stream_returns_sse_headers_and_notification_frame(self):
        login(self.client, user_id=7)
        self.model.seed_demo_if_empty.return_value = False
        self.model.list_for_user.return_value = [
            notification_row(id=4, category="watching", link="/map")
        ]

        response = self.client.get("/api/notifications/stream", buffered=False)
        try:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.mimetype, "text/event-stream")
            self.assertEqual(
                response.headers["Cache-Control"], "no-cache, no-transform"
            )
            self.assertEqual(response.headers["X-Accel-Buffering"], "no")
            self.assertEqual(response.headers["Connection"], "keep-alive")
            self.model.seed_demo_if_empty.assert_called_once_with(7)

            chunk = next(iter(response.response))
            if isinstance(chunk, bytes):
                chunk = chunk.decode("utf-8")
            lines = chunk.strip().splitlines()
            self.assertEqual(lines[0], "event: notifications")
            payload = json.loads(lines[1].removeprefix("data: "))
            self.assertEqual(payload["unread"], 1)
            self.assertEqual(payload["notifications"][0]["link"], "/map")
        finally:
            response.close()

    def test_stream_sends_keep_alive_when_payload_is_unchanged(self):
        login(self.client, user_id=7)
        self.model.seed_demo_if_empty.return_value = False
        row = notification_row(id=4, category="watching")
        self.model.list_for_user.side_effect = [[row], [row]]

        with patch("app.controllers.notification_controller.time.sleep"):
            response = self.client.get(
                "/api/notifications/stream", buffered=False
            )
            try:
                iterator = iter(response.response)
                first = next(iterator)
                second = next(iterator)
            finally:
                response.close()

        if isinstance(first, bytes):
            first = first.decode("utf-8")
        if isinstance(second, bytes):
            second = second.decode("utf-8")
        self.assertIn("event: notifications", first)
        self.assertEqual(second, ": keep-alive\n\n")


class NotificationTemplateTests(unittest.TestCase):
    def setUp(self):
        self.app, _, _ = create_notification_app()
        self.template = self.app.jinja_env.get_template(
            "partials/notification_center.html"
        )

    def test_notification_partial_only_renders_for_logged_in_users(self):
        logged_in = self.template.render(session={"user_id": 7})
        logged_out = self.template.render(session={})

        self.assertIn('id="notificationCenter"', logged_in)
        self.assertIn('id="notificationBell"', logged_in)
        self.assertIn('id="notificationBadge"', logged_in)
        self.assertIn('id="notificationClearAll"', logged_in)
        self.assertIn('id="notificationBannerRegion"', logged_in)
        self.assertEqual(logged_out.strip(), "")

    def test_base_layout_includes_notification_assets_and_csrf_meta(self):
        base = (
            ROOT_PATH / "app" / "templates" / "base.html"
        ).read_text(encoding="utf-8")
        header = (
            ROOT_PATH / "app" / "templates" / "partials" / "site_header.html"
        ).read_text(encoding="utf-8")

        self.assertIn('<meta name="csrf-token" content="{{ csrf_token() }}">', base)
        self.assertIn("css/notifications.css", base)
        self.assertIn("js/notifications.js", base)
        self.assertIn("partials/site_header.html", base)
        self.assertIn("partials/notification_center.html", header)

    def test_client_uses_sse_with_polling_fallback_and_csrf_headers(self):
        script = (
            ROOT_PATH / "app" / "static" / "js" / "notifications.js"
        ).read_text(encoding="utf-8")

        self.assertIn('meta[name="csrf-token"]', script)
        self.assertIn('"X-CSRFToken": csrfToken()', script)
        self.assertIn("new EventSource(STREAM_URL)", script)
        self.assertIn("window.setInterval", script)
        self.assertIn("state.stream.close()", script)


class InMemoryNotificationModel:
    serialize = staticmethod(NotificationModel.serialize)

    def __init__(self):
        self.rows = [
            notification_row(
                id=1,
                group_code="VAULT-02",
                category="direct",
                status="Completed",
                message="Your health vault was updated.",
                link="/vault",
            ),
            notification_row(
                id=2,
                group_code="MAP-04",
                category="watching",
                status="Completed",
                message="A trauma centre is available on the map.",
                link="/map",
            ),
        ]
        self.next_id = 3

    def seed_demo_if_empty(self, user_id):
        return False

    def list_for_user(self, user_id, limit=80):
        return list(self.rows)

    def create(
        self,
        user_id,
        group_code="ML-01",
        category="direct",
        status="In progress",
        message="",
        link="",
    ):
        self.rows.append(
            notification_row(
                id=self.next_id,
                group_code=group_code,
                category=category,
                status=status,
                message=message,
                link=link,
                created_at=CREATED_AT + datetime.timedelta(minutes=self.next_id),
            )
        )
        self.next_id += 1

    def mark_read(self, notification_id, user_id):
        for row in self.rows:
            if row["id"] == notification_id:
                row["read_at"] = READ_AT

    def mark_all_read(self, user_id):
        for row in self.rows:
            row["read_at"] = READ_AT

    def clear(self, notification_id, user_id):
        self.rows = [row for row in self.rows if row["id"] != notification_id]

    def clear_all(self, user_id):
        self.rows = []


class NotificationAcceptanceFlowTests(unittest.TestCase):
    def setUp(self):
        app = Flask(
            "medilink-notification-acceptance-tests",
            template_folder=str(ROOT_PATH / "app" / "templates"),
            static_folder=str(ROOT_PATH / "app" / "static"),
        )
        app.secret_key = "test-secret"
        app.testing = True
        app.config["WTF_CSRF_ENABLED"] = False
        app.config["RATELIMIT_ENABLED"] = False
        csrf.init_app(app)
        limiter.init_app(app)

        self.store = InMemoryNotificationModel()
        routes = NotificationRoutes()
        routes.controller.notification_model = self.store
        routes.register()
        app.register_blueprint(routes.bp)
        self.client = app.test_client()
        login(self.client, user_id=7)

    def test_notification_acceptance_flow_end_to_end(self):
        initial = self.client.get("/api/notifications").get_json()
        self.assertEqual(initial["unread"], 2)
        self.assertEqual(initial["counts"], {"direct": 1, "watching": 1})

        created = self.client.post(
            "/api/notifications/test",
            json={
                "group_code": "RX-09",
                "category": "watching",
                "status": "Action needed",
                "message": "Urgent prescription alert.",
                "link": "/prescriptions",
            },
        )
        self.assertEqual(created.status_code, 201)
        after_alert = created.get_json()
        self.assertEqual(after_alert["unread"], 3)
        self.assertEqual(after_alert["counts"], {"direct": 1, "watching": 2})
        new_alert = after_alert["notifications"][-1]
        self.assertEqual(new_alert["id"], 3)
        self.assertEqual(new_alert["link"], "/prescriptions")
        self.assertFalse(new_alert["is_read"])

        marked = self.client.post("/api/notifications/3/read")
        self.assertEqual(marked.status_code, 200)
        after_read = marked.get_json()
        self.assertEqual(after_read["unread"], 2)
        self.assertTrue(after_read["notifications"][-1]["is_read"])

        marked_all = self.client.post("/api/notifications/read-all")
        self.assertEqual(marked_all.status_code, 200)
        self.assertEqual(marked_all.get_json()["unread"], 0)

        cleared = self.client.post("/api/notifications/3/clear")
        self.assertEqual(cleared.status_code, 200)
        self.assertEqual(
            [item["id"] for item in cleared.get_json()["notifications"]], [1, 2]
        )

        cleared_all = self.client.post("/api/notifications/clear-all")
        self.assertEqual(cleared_all.status_code, 200)
        self.assertEqual(cleared_all.get_json()["notifications"], [])
        self.assertEqual(cleared_all.get_json()["unread"], 0)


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
            'card.addEventListener("click", function (event)',
            "window.location.href = link",
            "desktopAlert.onclick = function (event)",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.script)
        self.assertNotIn("notification-open", self.script)

    def test_client_rejects_external_notification_links(self):
        self.assertIn(
            'value.charAt(0) === "/" && value.charAt(1) !== "/"',
            self.script,
        )


if __name__ == "__main__":
    unittest.main()
