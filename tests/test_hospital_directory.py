import datetime
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.models import FacilityModel
from app.routes import DashboardRoutes, MapRoutes

import seed


ROOT = Path(__file__).resolve().parents[1]

DIRECTORY_HOSPITALS = {
    "Anandaban Hospital",
    "Ayurveda Hospital Naradevi",
    "Bajrabarahi Chapagaun Hospital",
    "Bhaktapur Cancer Hospital",
    "Blue Cross Hospital",
    "Chirayu National Hospital & Medical Institute",
    "Green City Hospital",
    "Helping Hands Community Hospital",
    "Kanti Children's Hospital",
    "Kathmandu Model Hospital",
    "Manmohan Memorial Community Hospital",
    "Manmohan Memorial Medical College & Teaching Hospital",
    "Mental Hospital Lagankhel",
    "MIDAT Hospital",
    "Nagarik Community Teaching Hospital",
    "Nepal Cancer Hospital & Research Centre",
    "Nepal Eye Hospital",
    "Om Hospital & Research Centre",
    "Paropakar Maternity & Women's Hospital",
    "Shahid Dharmabhakta National Transplant Center",
    "Shahid Gangalal National Heart Centre",
    "Siddhi Memorial Hospital",
    "Sukraraj Tropical & Infectious Disease Hospital",
    "Sumeru Hospital",
    "Tilganga Institute of Ophthalmology",
    "Vayodha Hospital",
}

class HospitalDirectoryDatasetTests(unittest.TestCase):
    def test_verified_trauma_conflicts_use_reconciled_live_values(self):
        by_name = {item["name"]: item for item in seed.TRAUMA_HOSPITALS}

        self.assertEqual(by_name["Bir Hospital"]["phone"], "+977-01-5321119")
        self.assertEqual(by_name["Patan Hospital"]["phone"], "+977-01-5422278")
        self.assertEqual(
            by_name["Kathmandu Medical College Teaching Hospital"]["phone"],
            "+977-01-4576152",
        )
        self.assertEqual(by_name["Shree Birendra Hospital"]["phone"], "+977-01-5371940")
        self.assertEqual(by_name["Nepal Police Hospital"]["phone"], "+977-01-5971940")
        self.assertEqual(
            by_name["HAMS Hospital"]["address"],
            "Mandikhatar Road, Dhumbarahi, Kathmandu",
        )
        self.assertEqual(
            by_name["Grande International Hospital"]["address"],
            "Dhapasi, Kathmandu",
        )
        self.assertEqual(
            by_name["Bhaktapur Hospital"]["address"],
            "Dudhpati, Bhaktapur",
        )
        for name in (
            "Bir Hospital",
            "Patan Hospital",
            "Kathmandu Medical College Teaching Hospital",
            "Shree Birendra Hospital",
            "Nepal Police Hospital",
            "Grande International Hospital",
            "HAMS Hospital",
            "Bhaktapur Hospital",
        ):
            self.assertEqual(by_name[name]["hours_badge"], "Open 24 hours")
            datetime.date.fromisoformat(by_name[name]["last_verified"])


class DirectoryHospitalDatasetTests(unittest.TestCase):
    def test_directory_hospitals_are_seeded_as_valid_hospitals(self):
        facilities = seed.DIRECTORY_HOSPITALS
        self.assertEqual(len(facilities), 26)
        self.assertEqual({item["name"] for item in facilities}, DIRECTORY_HOSPITALS)

        for item in facilities:
            with self.subTest(hospital=item["name"]):
                self.assertEqual(item["facility_type"], "hospital")
                self.assertIn(item["city"], {"Kathmandu", "Lalitpur", "Bhaktapur"})
                self.assertTrue(item["address"].strip())
                self.assertTrue(item["phone"].startswith("+977"))
                if item["specialty"] is not None:
                    self.assertTrue(item["specialty"].strip())
                self.assertTrue(item["overview"].strip())
                self.assertTrue(item["hours_badge"].strip())
                self.assertTrue(item["opd_hours"].strip())
                if item["er_hours"] is not None:
                    self.assertIn("24", item["er_hours"])
                for key in ("services", "departments", "facilities"):
                    self.assertIsInstance(item[key], list)
                self.assertTrue(item["services"])
                self.assertTrue(item["facilities"])
                self.assertGreaterEqual(item["latitude"], 27.55)
                self.assertLessEqual(item["latitude"], 27.8)
                self.assertGreaterEqual(item["longitude"], 85.2)
                self.assertLessEqual(item["longitude"], 85.5)

    def test_directory_entries_use_checked_values(self):
        by_name = {item["name"]: item for item in seed.DIRECTORY_HOSPITALS}

        bhaktapur_cancer = by_name["Bhaktapur Cancer Hospital"]
        self.assertEqual(bhaktapur_cancer["phone"], "+977-01-6611532")
        self.assertIsNone(bhaktapur_cancer["emergency_phone"])
        self.assertEqual(
            bhaktapur_cancer["opd_hours"],
            "Mon-Fri, 8:30 AM - 4:00 PM; closed Sat-Sun",
        )

        self.assertEqual(
            by_name["Tilganga Institute of Ophthalmology"]["opd_hours"],
            "Sun-Fri, 8:00 AM - 7:00 PM; closed Sat",
        )
        self.assertEqual(
            by_name["Nepal Eye Hospital"]["opd_hours"],
            "Sun-Fri, 9:00 AM - 3:00 PM; closed Sat",
        )
        self.assertEqual(
            by_name["Shahid Dharmabhakta National Transplant Center"]["opd_hours"],
            "Sun-Fri, 9:00 AM - 5:00 PM; closed Sat",
        )
        self.assertEqual(
            by_name["Nepal Cancer Hospital & Research Centre"]["phone"],
            "+977-01-5971666",
        )
        self.assertEqual(
            by_name["Anandaban Hospital"]["phone"],
            "+977-01-6218398",
        )

        om = by_name["Om Hospital & Research Centre"]
        self.assertEqual(om["phone"], "+977-01-4566178")
        self.assertEqual(om["emergency_phone"], "+977-01-4580000")
        self.assertIsNone(om["specialty"])
        self.assertEqual(om["tags"], "hospital, general")

        self.assertIsNone(by_name["Ayurveda Hospital Naradevi"]["er_hours"])
        self.assertEqual(
            by_name["Green City Hospital"]["opd_hours"],
            "Mon-Fri, 7:00 AM - 8:00 PM; Sat-Sun, 10:00 AM - 5:00 PM",
        )
        self.assertEqual(
            by_name["Bajrabarahi Chapagaun Hospital"]["er_hours"],
            "Open 24 hours",
        )

    def test_directory_does_not_duplicate_trauma_dataset_rows(self):
        trauma_names = {item["name"] for item in seed.TRAUMA_HOSPITALS}
        directory_names = {item["name"] for item in seed.DIRECTORY_HOSPITALS}
        self.assertEqual(len(trauma_names & directory_names), 0)


class _FakeSeedDB:
    def __init__(self):
        self.calls = []
        self.closed = False
        self.ids = {
            item["name"]: index
            for index, item in enumerate(seed.DIRECTORY_HOSPITALS, start=100)
        }

    def execute(self, query, params=None):
        self.calls.append((query, params))
        return 1

    def fetch_one(self, query, params=None):
        self.calls.append((query, params))
        self.assert_select(query)
        return {"id": self.ids[params[0]]}

    @staticmethod
    def assert_select(query):
        if not query.startswith("SELECT id FROM hospitals WHERE name = %s"):
            raise AssertionError(f"unexpected fetch_one query: {query}")

    def close(self):
        self.closed = True


class DirectoryHospitalSeedTests(unittest.TestCase):
    def test_seed_directory_hospitals_upserts_base_rows_and_normalized_children(self):
        fake_db = _FakeSeedDB()
        seed.seed_directory_hospitals(db=fake_db, verbose=False)

        self.assertFalse(fake_db.closed)
        base_rows = [
            (query, params)
            for query, params in fake_db.calls
            if query.startswith("INSERT INTO hospitals")
        ]
        self.assertEqual(len(base_rows), 26)
        for query, params in base_rows:
            self.assertIn("ON DUPLICATE KEY UPDATE", query)
            self.assertEqual(query.count("%s"), 15)
            self.assertEqual(len(params), 15)
            self.assertNotIn("services =", query)
            self.assertNotIn("departments =", query)
            self.assertNotIn("facilities =", query)

        params_by_name = {params[0]: params for _, params in base_rows}
        self.assertEqual(set(params_by_name), DIRECTORY_HOSPITALS)
        self.assertEqual(
            params_by_name["Bhaktapur Cancer Hospital"][11],
            "Mon-Fri, 8:30 AM - 4:00 PM; closed Sat-Sun",
        )
        self.assertIsNone(params_by_name["Bhaktapur Cancer Hospital"][5])
        self.assertEqual(
            params_by_name["Nepal Cancer Hospital & Research Centre"][4],
            "+977-01-5971666",
        )
        self.assertEqual(
            params_by_name["Anandaban Hospital"][4],
            "+977-01-6218398",
        )

        by_name = {item["name"]: item for item in seed.DIRECTORY_HOSPITALS}
        for name, item in by_name.items():
            hospital_id = fake_db.ids[name]
            for table in (
                "hospital_services",
                "hospital_departments",
                "hospital_facilities",
            ):
                self.assertIn(
                    (f"DELETE FROM {table} WHERE hospital_id = %s", (hospital_id,)),
                    fake_db.calls,
                )
            service_inserts = [
                params
                for query, params in fake_db.calls
                if query.startswith("INSERT INTO hospital_services")
                and params[0] == hospital_id
            ]
            self.assertEqual(len(service_inserts), len(item["services"]))
            department_inserts = [
                params
                for query, params in fake_db.calls
                if query.startswith("INSERT INTO hospital_departments")
                and params[0] == hospital_id
            ]
            self.assertEqual(len(department_inserts), len(item["departments"]))
            facility_inserts = [
                params
                for query, params in fake_db.calls
                if query.startswith("INSERT INTO hospital_facilities")
                and params[0] == hospital_id
            ]
            self.assertEqual(len(facility_inserts), len(item["facilities"]))

    def test_seed_directory_hospitals_replaces_child_rows_on_each_run(self):
        fake_db = _FakeSeedDB()
        seed.seed_directory_hospitals(db=fake_db, verbose=False)
        first_run_calls = len(fake_db.calls)
        seed.seed_directory_hospitals(db=fake_db, verbose=False)

        self.assertEqual(len(fake_db.calls), first_run_calls * 2)
        second_run_queries = [q for q, _ in fake_db.calls[first_run_calls:]]
        self.assertEqual(second_run_queries.count("DELETE FROM hospital_services WHERE hospital_id = %s"), 26)
        self.assertEqual(second_run_queries.count("DELETE FROM hospital_departments WHERE hospital_id = %s"), 26)
        self.assertEqual(second_run_queries.count("DELETE FROM hospital_facilities WHERE hospital_id = %s"), 26)

    def test_remove_stale_hospital_duplicates_skips_doctor_linked_rows(self):
        fake_db = _FakeSeedDB()
        seed._remove_stale_hospital_duplicates(fake_db)

        self.assertEqual(len(fake_db.calls), 1)
        query, params = fake_db.calls[0]
        self.assertTrue(query.startswith("DELETE h FROM hospitals h"))
        self.assertIn("JOIN trauma_centers t ON t.name = h.name", query)
        self.assertIn("LEFT JOIN doctors d ON d.hospital_id = h.id", query)
        self.assertIn("WHERE d.id IS NULL", query)
        self.assertIsNone(params)

    def test_sync_seed_data_invokes_directory_hospital_sync(self):
        class _TransactionDB:
            def __init__(self):
                self.calls = []

            def transaction(self):
                class _Context:
                    def __enter__(self_inner):
                        return self_inner

                    def __exit__(self_inner, *exc):
                        return False

                return _Context()

            def execute(self, query, params=None):
                self.calls.append((query, params))
                return 1

            def close(self):
                pass

        fake_db = _TransactionDB()
        with patch.object(seed, "Database", return_value=fake_db), patch.object(
            seed.DatabaseSeeder, "seed_specialties"
        ) as specialties, patch.object(
            seed.DatabaseSeeder, "seed_doctors"
        ) as doctors, patch.object(
            seed.DatabaseSeeder, "seed_trauma_centers"
        ) as trauma, patch.object(
            seed.DatabaseSeeder, "seed_directory_hospitals"
        ) as directory:
            seed.sync_seed_data()

        specialties.assert_called_once_with(fake_db)
        doctors.assert_called_once_with(fake_db, verbose=False)
        trauma.assert_called_once_with(fake_db, verbose=False)
        directory.assert_called_once_with(fake_db, verbose=False)
        self.assertEqual(len(fake_db.calls), 1)
        self.assertTrue(fake_db.calls[0][0].startswith("DELETE h FROM hospitals h"))


class _FakeFacilityDB:
    def __init__(self, hospitals=None, trauma=None):
        self.hospitals = hospitals or []
        self.trauma = trauma or []
        self.queries = []
        self.closed = False

    def fetch_all(self, query, params=None):
        self.queries.append((query, params))
        if "FROM hospitals" in query:
            return [dict(row) for row in self.hospitals]
        return [dict(row) for row in self.trauma]

    def close(self):
        self.closed = True


def _hospital_row(**overrides):
    row = {
        "id": 7,
        "name": "Om Hospital & Research Centre",
        "facility_type": "hospital",
        "address": "Chabahil, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-01-4566178",
        "specialty": "Multi-specialty & cardiac care",
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "services_summary": "Cardiology, Emergency",
        "latitude": 27.7175,
        "longitude": 85.3455,
    }
    row.update(overrides)
    return row


def _pharmacy_row(**overrides):
    row = {
        "id": 11,
        "name": "Seven To Seven Pharmacy",
        "facility_type": "pharmacy",
        "address": "Sinamangal, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-4112233",
        "specialty": "Pharmacy",
        "hours_badge": "Open 24 hours",
        "er_hours": "",
        "services_summary": "",
        "latitude": 27.69,
        "longitude": 85.34,
    }
    row.update(overrides)
    return row


def _trauma_row(**overrides):
    row = {
        "id": 3,
        "name": "Bir Hospital",
        "facility_type": "hospital",
        "address": "Mahaboudha, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-5321119",
        "specialty": "General Emergency Trauma",
        "trauma_level": "General Emergency Trauma",
        "trauma_capability": "general_emergency_trauma",
        "hours_badge": "Open 24 hours",
        "emergency_available": 1,
        "emergency_24_7": 1,
        "verification_status": "verified",
        "source_url": "https://example.com/bir",
        "last_verified": "2026-12-16",
        "latitude": 27.7056125,
        "longitude": 85.3137698,
    }
    row.update(overrides)
    return row


class HospitalDirectorySearchTests(unittest.TestCase):
    def test_all_search_includes_hospitals_pharmacies_and_trauma(self):
        fake_db = _FakeFacilityDB(
            hospitals=[_hospital_row(), _pharmacy_row()], trauma=[_trauma_row()]
        )
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel().search_hospitals()

        names = [item["name"] for item in results]
        self.assertEqual(
            names,
            ["Bir Hospital", "Om Hospital & Research Centre", "Seven To Seven Pharmacy"],
        )
        self.assertEqual(len(fake_db.queries), 3)
        by_name = {item["name"]: item for item in results}
        self.assertEqual(by_name["Bir Hospital"]["category"], "trauma")
        self.assertIs(by_name["Bir Hospital"]["open_24_7"], True)
        self.assertEqual(by_name["Bir Hospital"]["services_summary"], "")
        self.assertEqual(by_name["Seven To Seven Pharmacy"]["category"], "pharmacy")
        self.assertEqual(by_name["Seven To Seven Pharmacy"]["categoryLabel"], "Pharmacy")
        self.assertIs(by_name["Seven To Seven Pharmacy"]["open_24_7"], True)
        self.assertEqual(by_name["Om Hospital & Research Centre"]["category"], "specialty")
        self.assertIs(by_name["Om Hospital & Research Centre"]["open_24_7"], True)

    def test_pharmacy_category_only_queries_pharmacies_and_supports_open24(self):
        fake_db = _FakeFacilityDB(hospitals=[_pharmacy_row()])
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel().search_hospitals(
                q="seven", category="pharmacy", city="Kathmandu", open24=True
            )

        self.assertEqual(len(results), 1)
        self.assertEqual(len(fake_db.queries), 1)
        query, params = fake_db.queries[0]
        self.assertIn("facility_type = 'pharmacy'", query)
        self.assertIn("hours_badge LIKE %s OR er_hours LIKE %s", query)
        self.assertEqual(params, ("%seven%",) * 4 + ("%Kathmandu%", "%24%", "%24%"))

    def test_duplicate_exact_names_prefer_the_verified_trauma_row(self):
        fake_db = _FakeFacilityDB(
            hospitals=[
                _hospital_row(
                    id=1,
                    name="Bir Hospital",
                    phone="+977-01-0000000",
                    specialty="",
                )
            ],
            trauma=[_trauma_row()],
        )
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel().search_hospitals()

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["category"], "trauma")
        self.assertEqual(results[0]["phone"], "+977-01-5321119")


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)
    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)
    return bp


def create_hospital_search_app(model):
    app = Flask(
        "medilink-hospital-directory-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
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
                ("/", "home", "home"),
                ("/about", "about", "about"),
                ("/contact", "contact", "contact"),
                ("/privacy-policy", "privacy", "privacy"),
                ("/terms-of-use", "terms", "terms"),
                ("/first-aid", "first_aid", "first_aid"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "auth",
            [
                ("/login", "login", "login"),
                ("/signup", "signup", "signup"),
                ("/logout", "logout", "logout"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint("doctors", [("/doctors", "search", "doctors")])
    )
    app.register_blueprint(
        _stub_blueprint("profile", [("/profile", "profile", "profile")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "prescriptions",
            [("/prescription-checker", "checker", "prescription-checker")],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "prescription_records",
            [("/prescriptions", "dashboard", "prescriptions")],
        )
    )
    app.register_blueprint(
        _stub_blueprint("vault", [("/vault", "vault", "vault")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "health_history",
            [("/health-history", "index", "health-history")],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "emergency",
            [
                ("/emergency-contact", "emergency_contact", "emergency-contact"),
                ("/emergency-support", "emergency_support", "emergency-support"),
                ("/emergency-qr", "emergency_qr", "emergency-qr"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "hospital",
            [("/hospitalprofile", "profile", "hospitalprofile")],
        )
    )

    dashboard_routes = DashboardRoutes()
    dashboard_routes.register()
    app.register_blueprint(dashboard_routes.bp)

    with patch("app.controllers.map_controller.FacilityModel", return_value=model):
        map_routes = MapRoutes()
        map_routes.register()
        app.register_blueprint(map_routes.bp)

    return app


class HospitalDirectoryPageTests(unittest.TestCase):
    def setUp(self):
        self.model = unittest.mock.Mock()
        self.model.search_hospitals.return_value = [
            {
                "id": "hospital-7",
                "name": "Om Hospital & Research Centre",
                "category": "specialty",
                "categoryLabel": "Specialty Hospital",
                "specialty": "Multi-specialty & cardiac care",
                "services_summary": "Cardiology, Emergency",
                "city": "Kathmandu",
                "address": "Chabahil, Kathmandu 44600",
                "phone": "+977-01-4566178",
                "hours_text": "Open 24 hours",
                "open_24_7": True,
                "lat": 27.7175,
                "lng": 85.3455,
            }
        ]
        self.app = create_hospital_search_app(self.model)
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def test_page_uses_canonical_model_and_shared_portal_shell(self):
        response = self.client.get(
            "/hospitalsearch",
            query_string={
                "keyword": "om",
                "category": "pharmacy",
                "city": "Kathmandu",
                "open_24_7": "1",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.model.search_hospitals.assert_called_once_with()
        html = response.get_data(as_text=True)
        self.assertIn('class="portal-shell"', html)
        self.assertIn('id="portalMenu"', html)
        self.assertIn("js/portal-menu.js", html)
        self.assertIn("js/hospitalsearch.js", html)
        self.assertIn("css/portal.css", html)
        self.assertIn("css/hospitalsearch.css", html)
        self.assertIn('id="mlSearchForm"', html)
        self.assertIn('action="/hospitalsearch"', html)
        self.assertIn('value="om"', html)
        self.assertIn('value="pharmacy" selected', html)
        self.assertIn('value="Kathmandu" selected', html)
        self.assertIn('name="open_24_7" value="1" checked', html)
        self.assertIn('id="mlHospitals"', html)
        self.assertIn("Om Hospital", html)
        self.assertIn("Research Centre", html)
        self.assertIn('data-profile-base="/hospitalprofile/"', html)

    def test_standalone_route_is_part_of_map_blueprint(self):
        rules = {rule.rule: rule.endpoint for rule in self.app.url_map.iter_rules()}
        self.assertEqual(rules["/hospitalsearch"], "map.hospital_search")


class HospitalDirectoryAssetTests(unittest.TestCase):
    def setUp(self):
        self.template = (
            ROOT / "app" / "templates" / "hospitalsearch.html"
        ).read_text(encoding="utf-8")
        self.script = (
            ROOT / "app" / "static" / "js" / "hospitalsearch.js"
        ).read_text(encoding="utf-8")
        self.styles = (
            ROOT / "app" / "static" / "css" / "hospitalsearch.css"
        ).read_text(encoding="utf-8")

    def test_template_has_search_filters_detail_and_actions(self):
        for marker in (
            'id="mlSearchInput"',
            'id="mlCategorySelect"',
            'id="mlCitySelect"',
            'id="mlOpen24Checkbox"',
            'id="mlDirectoryList"',
            'id="mlDetailName"',
            'id="mlDetailPhone"',
            'id="mlDetailHours"',
            'id="mlCallBtn"',
            'id="mlDirectionsLink"',
            'id="mlProfileLink"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.template)

    def test_script_keeps_pharmacies_and_trauma_centers(self):
        self.assertNotIn('category !== "pharmacy"', self.script)
        self.assertNotIn('category !== "trauma"', self.script)
        self.assertIn("row.open_24_7", self.script)
        self.assertIn("row.emergency_24_7", self.script)
        self.assertIn("h.tags.includes(selectedCategory)", self.script)

    def test_profile_link_handles_hospitals_and_trauma_centers_only(self):
        self.assertIn(r"^hospital-(\d+)$", self.script)
        self.assertIn(r"^trauma-(\d+)$", self.script)
        self.assertIn("trauma/${traumaMatch[1]}", self.script)
        self.assertIn('toLowerCase() === "pharmacy"', self.script)
        self.assertNotIn("/hospitalprofile/${encodeURIComponent(h.id)}", self.script)
        self.assertIn("profileLink.classList.add", self.script)

    def test_search_filters_use_shared_select_control(self):
        self.assertIn(
            'id="mlCategorySelect" name="category" class="field select-control"',
            self.template,
        )
        self.assertIn(
            'id="mlCitySelect" name="city" class="field select-control"',
            self.template,
        )

    def test_directions_link_sends_coordinates_and_facility_name(self):
        self.assertIn('params.set("lat"', self.script)
        self.assertIn('params.set("lng"', self.script)
        self.assertIn('params.set("q"', self.script)

    def test_directory_is_linked_from_shared_navigation_and_shortcuts(self):
        for relative in (
            "app/templates/partials/portal_menu.html",
            "app/templates/partials/site_header.html",
            "app/templates/homepage.html",
            "app/templates/dashboard.html",
        ):
            with self.subTest(template=relative):
                text = (ROOT / relative).read_text(encoding="utf-8")
                self.assertIn("map.hospital_search", text)

    def test_styles_include_directory_layout_and_responsive_rules(self):
        for marker in (
            ".search-bar",
            ".map-layout",
            ".facility-grid",
            ".facility-item",
            ".detail-card",
            ".badge-pharmacy",
            "@media (max-width: 960px)",
            "prefers-reduced-motion: reduce",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.styles)


if __name__ == "__main__":
    unittest.main()
