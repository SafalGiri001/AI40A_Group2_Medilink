import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf
from app.models.hospital_model import HospitalModel
from app.routes.hospital_routes import HospitalRoutes


ROOT = Path(__file__).resolve().parents[1]


def create_hospital_app(csrf_enabled=False):
    app = Flask(
        "medilink-hospital-review-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = csrf_enabled
    csrf.init_app(app)

    @app.context_processor
    def inject_current_year():
        return {"current_year": 2026}

    auth = Blueprint("auth", __name__)

    @auth.get("/login")
    def login():
        return "login"

    @auth.get("/signup")
    def signup():
        return "signup"

    @auth.post("/logout")
    def logout():
        return "logout"

    app.register_blueprint(auth)

    def add_stub(name, routes):
        bp = Blueprint(name, __name__)
        for rule, endpoint, response in routes:
            bp.add_url_rule(rule, endpoint, lambda response=response: response)
        app.register_blueprint(bp)

    add_stub(
        "pages",
        [
            ("/", "home", "home"),
            ("/about", "about", "about"),
            ("/contact", "contact", "contact"),
            ("/privacy-policy", "privacy", "privacy"),
            ("/terms-of-use", "terms", "terms"),
            ("/first-aid", "first_aid", "first-aid"),
        ],
    )
    add_stub(
        "emergency",
        [
            ("/emergency-contact", "emergency_contact", "emergency-contact"),
            ("/emergency-support", "emergency_support", "emergency-support"),
            ("/emergencyfinder", "emergency_finder", "emergency-finder"),
            ("/emergency-qr", "emergency_qr", "emergency-qr"),
        ],
    )
    add_stub(
        "map",
        [
            ("/map", "facility_map", "map"),
            ("/hospitalsearch", "hospital_search", "hospitalsearch"),
        ],
    )
    add_stub(
        "doctors",
        [
            ("/doctors", "search", "doctors"),
            ("/doctors/<int:doctor_id>", "doctor_detail", "doctor-detail"),
        ],
    )
    add_stub(
        "profile",
        [
            ("/profile", "profile", "profile"),
            ("/profile/photo", "profile_photo", "profile-photo"),
        ],
    )
    for name, rule, endpoint in (
        ("calendar", "/calendar", "index"),
        ("dashboard", "/dashboard", "dashboard"),
        ("feedback", "/feedback", "index"),
        ("health_history", "/health-history", "index"),
        ("medicine_reminder", "/medicine-reminder", "index"),
        ("prescriptions", "/prescription-checker", "checker"),
        ("prescription_records", "/prescriptions", "dashboard"),
        ("vault", "/vault", "vault"),
    ):
        add_stub(name, [(rule, endpoint, name)])

    hospital_routes = HospitalRoutes()
    hospital_routes.register()
    app.register_blueprint(hospital_routes.bp)
    return app, hospital_routes.controller


def sample_hospital():
    return {
        "id": 4,
        "name": "Test Hospital",
        "city": "Kathmandu",
        "overview": "Overview",
        "address": "Test address",
        "phone": "123",
        "opd_hours": "8-5",
        "er_hours": "24 hours",
        "emergency_phone": "911",
        "departments": [],
        "facilities": [],
    }


class FakeDatabase:
    def __init__(self, one_rows=None, all_rows=None, affected=1, lastrowid=77):
        self.one_rows = list(one_rows or [])
        self.all_rows = list(all_rows or [])
        self.affected = affected
        self.lastrowid = lastrowid
        self.calls = []
        self.in_transaction = False
        self.commits = 0
        self.rollbacks = 0

    def fetch_one(self, query, params=None):
        self.calls.append(("fetch_one", query, params))
        return self.one_rows.pop(0) if self.one_rows else None

    def fetch_all(self, query, params=None):
        self.calls.append(("fetch_all", query, params))
        return self.all_rows.pop(0) if self.all_rows else []

    def execute(self, query, params=None):
        self.calls.append(("execute", query, params))
        return self.lastrowid

    def transaction(self):
        db = self

        class _Transaction:
            def __enter__(self):
                db.in_transaction = True
                db.calls.append(("transaction_enter", "", None))
                return db

            def __exit__(self, exc_type, exc, tb):
                db.in_transaction = False
                if exc_type is None:
                    db.commits += 1
                else:
                    db.rollbacks += 1
                return False

        return _Transaction()

    def close(self):
        pass


class HospitalReviewControllerTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_hospital_app()
        self.client = self.app.test_client()

    def _log_in(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def _sample_review(self, **overrides):
        review = {
            "id": 77,
            "patient_name": "Asha Rai",
            "rating": 5,
            "comment": "Very helpful hospital experience.",
            "created_at": "2026-12-21 10:00:00",
            "updated_at": None,
            "display_date": "21 Dec 2026",
            "edited": False,
            "is_own": True,
            "rating_average": 5.0,
            "review_count": 1,
        }
        review.update(overrides)
        return review

    def test_review_routes_require_login(self):
        for method, path in (
            ("POST", "/api/hospitals/4/reviews"),
            ("PUT", "/api/hospitals/4/reviews/77"),
            ("PATCH", "/api/hospitals/4/reviews/77"),
            ("DELETE", "/api/hospitals/4/reviews/77"),
        ):
            with self.subTest(method=method):
                response = self.client.open(
                    path, method=method, json={"rating": 5, "comment": "Good care"}
                )
                self.assertEqual(response.status_code, 401)

    @patch(
        "app.controllers.hospital_controller.HospitalModel.get_patient_name",
        return_value="Asha Rai",
    )
    @patch("app.controllers.hospital_controller.HospitalModel.add_review")
    def test_create_review_saves_for_the_signed_in_user(
        self, add_review, get_patient_name
    ):
        self._log_in()
        add_review.return_value = (self._sample_review(), None)

        response = self.client.post(
            "/api/hospitals/4/reviews",
            json={"rating": 5, "comment": "  Very helpful hospital experience.  "},
        )

        self.assertEqual(response.status_code, 201)
        add_review.assert_called_once_with(
            4, 1, "Asha Rai", 5, "Very helpful hospital experience."
        )
        review = response.get_json()["review"]
        self.assertEqual(review["display_date"], "21 Dec 2026")
        self.assertTrue(review["is_own"])

    @patch("app.controllers.hospital_controller.HospitalModel.add_review")
    def test_create_review_validates_rating_and_comment(self, add_review):
        self._log_in()
        for payload in (
            {"rating": True, "comment": "Valid enough"},
            {"rating": 0, "comment": "Valid enough"},
            {"rating": 6, "comment": "Valid enough"},
            {"rating": "five", "comment": "Valid enough"},
            {"rating": 4.9, "comment": "Valid enough"},
            {"rating": 5, "comment": ["not", "text"]},
            {"rating": 5, "comment": {"text": "not text"}},
            {"rating": 5, "comment": " a "},
            {"rating": 5, "comment": "x" * 1001},
        ):
            with self.subTest(payload=payload):
                response = self.client.post(
                    "/api/hospitals/4/reviews", json=payload
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.get_json())
        add_review.assert_not_called()

    @patch("app.controllers.hospital_controller.HospitalModel.add_review")
    def test_create_review_duplicate_and_missing_hospital(self, add_review):
        self._log_in()
        for error, status, message in (
            ("duplicate_review", 409, "already reviewed"),
            ("hospital_not_found", 404, "Hospital not found"),
        ):
            with self.subTest(error=error):
                add_review.return_value = (None, error)
                response = self.client.post(
                    "/api/hospitals/4/reviews",
                    json={"rating": 5, "comment": "Another review"},
                )
                self.assertEqual(response.status_code, status)
                self.assertIn(message, response.get_json()["error"])

    @patch("app.controllers.hospital_controller.HospitalModel.update_review")
    def test_update_review_returns_updated_review(self, update_review):
        self._log_in()
        updated = self._sample_review(
            rating=4,
            comment="Updated hospital experience.",
            updated_at="2026-12-22 09:00:00",
            edited=True,
        )
        update_review.return_value = (updated, None)

        response = self.client.put(
            "/api/hospitals/4/reviews/77",
            json={"rating": 4, "comment": "Updated hospital experience."},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["review"]["rating"], 4)
        update_review.assert_called_once_with(
            4, 77, 1, 4, "Updated hospital experience."
        )

    @patch("app.controllers.hospital_controller.HospitalModel.update_review")
    def test_update_review_forbidden_and_missing(self, update_review):
        self._log_in()
        for error, expected in (
            ("not_owner", 403),
            ("review_not_found", 404),
        ):
            with self.subTest(error=error):
                update_review.return_value = (None, error)
                response = self.client.patch(
                    "/api/hospitals/4/reviews/77",
                    json={"rating": 4, "comment": "Updated hospital experience."},
                )
                self.assertEqual(response.status_code, expected)
                self.assertIn("error", response.get_json())

    @patch("app.controllers.hospital_controller.HospitalModel.delete_review")
    def test_delete_review_returns_updated_summary(self, delete_review):
        self._log_in()
        delete_review.return_value = (
            {"deleted_id": 77, "rating_average": 4.3, "review_count": 2},
            None,
        )

        response = self.client.delete("/api/hospitals/4/reviews/77")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"deleted_id": 77, "rating_average": 4.3, "review_count": 2},
        )
        delete_review.assert_called_once_with(4, 77, 1)

    @patch("app.controllers.hospital_controller.HospitalModel.get_reviews")
    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    def test_hospital_profile_shows_reviews_dates_and_own_actions(
        self, get_by_id, get_reviews
    ):
        self._log_in()
        get_by_id.return_value = sample_hospital()
        get_reviews.return_value = [
            self._sample_review(
                rating=4,
                comment="My own updated hospital experience.",
                updated_at="2026-12-22 09:00:00",
                edited=True,
            ),
            {
                "id": 78,
                "patient_name": "Other Patient",
                "rating": 5,
                "comment": "Another patient experience.",
                "created_at": "2026-12-12 10:00:00",
                "updated_at": None,
                "display_date": "12 Dec 2026",
                "edited": False,
                "is_own": False,
            },
        ]

        response = self.client.get("/hospitalprofile/4")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        get_reviews.assert_called_once_with(4, 1)
        self.assertIn('id="hospitalReviews"', html)
        self.assertIn("js/hospital-reviews.js", html)
        self.assertIn("Rated 4.5 out of 5 from 2 reviews.", html)
        self.assertIn("21 Dec 2026", html)
        self.assertIn("Edited", html)
        self.assertIn("12 Dec 2026", html)
        self.assertIn("My own updated hospital experience.", html)
        self.assertIn("Another patient experience.", html)
        self.assertIn("Your review", html)
        self.assertIn(
            '<article class="review-item own-review" data-review-id="77" '
            'tabindex="0" aria-label="Your review. Activate to edit.">',
            html,
        )
        self.assertEqual(html.count("review-item own-review"), 1)
        self.assertIn('<article class="review-item" data-review-id="78">', html)
        self.assertNotIn('class="review-actions"', html)
        self.assertNotIn('data-review-action="edit"', html)
        self.assertNotIn('data-review-action="delete"', html)
        self.assertIn('<div id="hospitalReviewFormWrap" hidden>', html)
        self.assertIn('id="hospitalDeleteReviewBtn" hidden', html)
        self.assertIn('id="hospitalReviewOwnNote">', html)
        self.assertIn("Edit your review", html)
        self.assertIn("Save changes", html)
        self.assertIn("My own updated hospital experience.</textarea>", html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_reviews")
    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    def test_hospital_profile_allows_form_without_existing_review(
        self, get_by_id, get_reviews
    ):
        self._log_in()
        get_by_id.return_value = sample_hospital()
        get_reviews.return_value = [
            {
                "id": 78,
                "patient_name": "Other Patient",
                "rating": 5,
                "comment": "Another patient experience.",
                "created_at": "2026-12-12 10:00:00",
                "updated_at": None,
                "display_date": "12 Dec 2026",
                "edited": False,
                "is_own": False,
            }
        ]

        response = self.client.get("/hospitalprofile/4")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("12 Dec 2026", html)
        self.assertIn('<div id="hospitalReviewFormWrap">', html)
        self.assertIn(
            '<p class="review-own-note" id="hospitalReviewOwnNote" hidden>', html
        )
        self.assertIn("Write a review", html)
        self.assertIn("Submit review", html)
        self.assertNotIn("review-item own-review", html)
        self.assertNotIn('class="review-actions"', html)
        self.assertNotIn('data-review-action="edit"', html)
        self.assertIn('id="hospitalDeleteReviewBtn" hidden', html)
        self.assertIn('id="hospitalCancelEditBtn" hidden', html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_reviews")
    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    def test_guest_sees_reviews_and_login_prompt(self, get_by_id, get_reviews):
        get_by_id.return_value = sample_hospital()
        get_reviews.return_value = [
            self._sample_review(is_own=False, patient_name="Other Patient")
        ]

        response = self.client.get("/hospitalprofile/4")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        get_reviews.assert_called_once_with(4, None)
        self.assertIn("Very helpful hospital experience.", html)
        self.assertIn("21 Dec 2026", html)
        self.assertIn("to write a review", html)
        self.assertNotIn('id="hospitalReviewForm"', html)
        self.assertNotIn('data-review-action="edit"', html)


class HospitalReviewModelTests(unittest.TestCase):
    @patch("app.models.hospital_model.Database")
    def test_get_reviews_serializes_dates_and_puts_own_first(self, database_class):
        raw_reviews = [
            {
                "id": 1,
                "user_id": 9,
                "patient_name": "Other Patient",
                "rating": 5,
                "comment": "Great hospital.",
                "created_at": datetime(2026, 12, 20, 9, 30),
                "updated_at": None,
            },
            {
                "id": 2,
                "user_id": 7,
                "patient_name": "Asha Rai",
                "rating": 4,
                "comment": "My own review.",
                "created_at": datetime(2026, 12, 21, 8, 0),
                "updated_at": datetime(2026, 12, 22, 10, 0),
            },
        ]
        db = FakeDatabase(all_rows=[raw_reviews])
        database_class.return_value = db

        reviews = HospitalModel.get_reviews(4, user_id=7)

        own = reviews[0]
        self.assertEqual(own["id"], 2)
        self.assertTrue(own["is_own"])
        self.assertTrue(own["edited"])
        self.assertEqual(own["display_date"], "21 Dec 2026")
        self.assertNotIn("user_id", own)
        self.assertFalse(reviews[1]["is_own"])
        self.assertEqual(reviews[1]["patient_name"], "Other Patient")
        self.assertEqual(db.calls[0][2], (4,))

    @patch("app.models.hospital_model.Database")
    def test_add_review_stores_user_and_returns_summary(self, database_class):
        created_row = {
            "id": 77,
            "user_id": 7,
            "patient_name": "Asha Rai",
            "rating": 5,
            "comment": "Very helpful hospital experience.",
            "created_at": datetime(2026, 12, 21, 10, 0),
            "updated_at": None,
        }
        db = FakeDatabase(
            one_rows=[
                {"id": 4},
                None,
                {"total": 2, "average": 4.5},
                created_row,
            ],
            lastrowid=77,
        )
        database_class.return_value = db

        review, error = HospitalModel.add_review(
            4, 7, "Asha Rai", 5, "Very helpful hospital experience."
        )

        self.assertIsNone(error)
        self.assertEqual(review["id"], 77)
        self.assertTrue(review["is_own"])
        self.assertEqual(review["display_date"], "21 Dec 2026")
        self.assertEqual(review["rating_average"], 4.5)
        self.assertEqual(review["review_count"], 2)
        inserts = [
            params
            for kind, query, params in db.calls
            if kind == "execute" and query.strip().startswith("INSERT")
        ]
        self.assertEqual(
            inserts[0],
            (4, 7, "Asha Rai", 5, "Very helpful hospital experience."),
        )

    @patch("app.models.hospital_model.Database")
    def test_add_review_rejects_missing_hospital_and_duplicates(
        self, database_class
    ):
        db = FakeDatabase(one_rows=[None])
        database_class.return_value = db
        review, error = HospitalModel.add_review(
            999, 7, "Asha Rai", 5, "Review"
        )
        self.assertIsNone(review)
        self.assertEqual(error, "hospital_not_found")

        db = FakeDatabase(one_rows=[{"id": 4}, {"id": 77}])
        database_class.return_value = db
        review, error = HospitalModel.add_review(
            4, 7, "Asha Rai", 5, "Review again"
        )
        self.assertIsNone(review)
        self.assertEqual(error, "duplicate_review")
        self.assertFalse(any(kind == "execute" for kind, _, _ in db.calls))

    @patch("app.models.hospital_model.Database")
    def test_update_review_only_allows_owner(self, database_class):
        for one_rows, expected in (
            ([None], "review_not_found"),
            ([{"id": 77, "user_id": 9}], "not_owner"),
        ):
            with self.subTest(expected=expected):
                db = FakeDatabase(one_rows=one_rows)
                database_class.return_value = db
                review, error = HospitalModel.update_review(
                    4, 77, 7, 4, "Trying to edit another user's review."
                )
                self.assertIsNone(review)
                self.assertEqual(error, expected)
                self.assertFalse(any(kind == "execute" for kind, _, _ in db.calls))

    @patch("app.models.hospital_model.Database")
    def test_update_review_updates_own_row_and_summary(self, database_class):
        updated_row = {
            "id": 77,
            "user_id": 7,
            "patient_name": "Asha Rai",
            "rating": 4,
            "comment": "Updated hospital experience.",
            "created_at": datetime(2026, 12, 21, 10, 0),
            "updated_at": datetime(2026, 12, 22, 9, 0),
        }
        db = FakeDatabase(
            one_rows=[
                {"id": 77, "user_id": 7},
                {"total": 1, "average": 4.0},
                updated_row,
            ]
        )
        database_class.return_value = db

        review, error = HospitalModel.update_review(
            4, 77, 7, 4, "Updated hospital experience."
        )

        self.assertIsNone(error)
        self.assertEqual(review["rating"], 4)
        self.assertTrue(review["edited"])
        self.assertEqual(review["rating_average"], 4.0)
        update_params = [
            params
            for kind, query, params in db.calls
            if kind == "execute" and "UPDATE hospital_reviews" in query
        ]
        self.assertEqual(
            update_params, [(4, "Updated hospital experience.", 77, 4, 7)]
        )

    @patch("app.models.hospital_model.Database")
    def test_delete_review_removes_own_row_and_returns_summary(
        self, database_class
    ):
        for one_rows, expected in (
            ([None], "review_not_found"),
            ([{"id": 77, "user_id": 9}], "not_owner"),
        ):
            with self.subTest(expected=expected):
                db = FakeDatabase(one_rows=one_rows)
                database_class.return_value = db
                result, error = HospitalModel.delete_review(4, 77, 7)
                self.assertIsNone(result)
                self.assertEqual(error, expected)
                self.assertFalse(any(kind == "execute" for kind, _, _ in db.calls))

        db = FakeDatabase(
            one_rows=[
                {"id": 77, "user_id": 7},
                {"total": 2, "average": 4.3},
            ]
        )
        database_class.return_value = db
        result, error = HospitalModel.delete_review(4, 77, 7)

        self.assertIsNone(error)
        self.assertEqual(
            result,
            {"deleted_id": 77, "rating_average": 4.3, "review_count": 2},
        )
        deletes = [
            params
            for kind, query, params in db.calls
            if kind == "execute" and query.strip().startswith("DELETE")
        ]
        self.assertEqual(deletes, [(77, 4, 7)])


if __name__ == "__main__":
    unittest.main()
