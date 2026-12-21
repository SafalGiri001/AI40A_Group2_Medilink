import unittest
from pathlib import Path
from unittest.mock import Mock

from flask import Flask

from app.extensions import csrf, limiter
from app.models.notification_model import NotificationModel
from app.routes.notification_routes import NotificationRoutes


ROOT_PATH = Path(__file__).resolve().parents[1]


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


if __name__ == "__main__":
    unittest.main()
