import datetime
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.models.facility_model import FacilityModel
from app.routes.dashboard_routes import DashboardRoutes
from app.routes.map_routes import MapRoutes

import seed


ROOT = Path(__file__).resolve().parents[1]

MISSING_HOSPITALS = {
    "Kathmandu Model Hospital",
    "Om Hospital & Research Centre",
    "Vayodha Hospital",
    "Sukraraj Tropical & Infectious Disease Hospital",
    "Paropakar Maternity & Women's Hospital",
    "Nepal Cancer Hospital & Research Centre",
    "Bhaktapur Cancer Hospital",
    "Siddhi Memorial Hospital",
    "Kanti Children's Hospital",
    "Shahid Gangalal National Heart Centre",
}


class HospitalDirectoryDatasetTests(unittest.TestCase):
    def test_missing_hospitals_are_seeded_as_valid_hospitals(self):
        facilities = seed.DIRECTORY_HOSPITALS
        self.assertEqual(len(facilities), 10)
        self.assertEqual({item["name"] for item in facilities}, MISSING_HOSPITALS)

        for item in facilities:
            with self.subTest(hospital=item["name"]):
                self.assertEqual(item["facility_type"], "hospital")
                self.assertIn(item["city"], {"Kathmandu", "Lalitpur", "Bhaktapur"})
                self.assertTrue(item["address"].strip())
                self.assertTrue(item["phone"].startswith("+977"))
                self.assertTrue(item["specialty"].strip())
                self.assertIn("24", item["hours_badge"])
                self.assertIn("24", item["er_hours"])
                self.assertTrue(item["services"])
                self.assertTrue(item["opd_hours"].strip())
                self.assertTrue(item["overview"].strip())
                self.assertTrue(item["departments"])
                self.assertTrue(item["facilities"])
                for department in item["departments"]:
                    for key in ("name", "tags", "doctor", "role"):
                        self.assertTrue(department[key].strip())
                for facility in item["facilities"]:
                    for key in ("name", "desc"):
                        self.assertTrue(facility[key].strip())
                self.assertGreaterEqual(item["latitude"], 27.6)
                self.assertLessEqual(item["latitude"], 27.8)
                self.assertGreaterEqual(item["longitude"], 85.2)
                self.assertLessEqual(item["longitude"], 85.5)

    def test_doctor_hospitals_have_complete_profile_details(self):
        hospital_names = {item[0] for item in seed.HOSPITALS}
        self.assertEqual(set(seed.HOSPITAL_PROFILES), hospital_names)

        for name, profile in seed.HOSPITAL_PROFILES.items():
            with self.subTest(hospital=name):
                self.assertTrue(profile["overview"].strip())
                self.assertTrue(profile["opd_hours"].strip())
                self.assertTrue(profile["er_hours"].strip())
                self.assertTrue(profile["departments"])
                self.assertTrue(profile["facilities"])
                self.assertTrue(profile["services"])
                self.assertTrue(profile["tags"].strip())
                self.assertTrue(profile["entrance"].strip())
                self.assertTrue(profile["emergency_phone"].startswith("+977"))

    def test_every_seeded_hospital_has_a_local_photo_asset(self):
        hospital_names = {item[0] for item in seed.HOSPITALS}
        directory_names = {item["name"] for item in seed.DIRECTORY_HOSPITALS}
        self.assertEqual(set(seed.HOSPITAL_PHOTOS), hospital_names | directory_names)

        for name in sorted(hospital_names | directory_names):
            with self.subTest(hospital=name):
                photo = seed.hospital_photo(name)
                self.assertTrue(photo.startswith("images/hospitals/"))
                asset = ROOT / "app" / "static" / photo
                self.assertTrue(asset.is_file(), asset)
                self.assertGreater(asset.stat().st_size, 1000)

    def test_stale_hospital_aliases_share_the_canonical_photo(self):
        for alias, canonical in seed.HOSPITAL_PHOTO_ALIASES.items():
            with self.subTest(alias=alias):
                self.assertEqual(
                    seed.hospital_photo(alias),
                    seed.hospital_photo(canonical),
                )

    def test_directory_does_not_duplicate_or_replace_trauma_dataset_rows(self):
        trauma_names = {item["name"] for item in seed.TRAUMA_HOSPITALS}
        directory_names = {item["name"] for item in seed.DIRECTORY_HOSPITALS}
        self.assertEqual(len(trauma_names & directory_names), 0)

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


class _FakeSeedDB:
    def __init__(self):
        self.calls = []
        self.closed = False

    def execute(self, query, params=None):
        self.calls.append((query, params))
        return 1

    def close(self):
        self.closed = True


class HospitalDirectorySeedTests(unittest.TestCase):
    def test_seed_directory_hospitals_upserts_only_verified_hospitals(self):
        fake_db = _FakeSeedDB()
        seed.seed_directory_hospitals(db=fake_db, verbose=False)

        self.assertEqual(len(fake_db.calls), 10)
        self.assertFalse(fake_db.closed)
        for query, params in fake_db.calls:
            self.assertTrue(query.startswith("INSERT INTO hospitals"))
            self.assertIn("ON DUPLICATE KEY UPDATE", query)
            self.assertIn("photo = new.photo", query)
            self.assertEqual(query.count("%s"), 17)
            self.assertEqual(len(params), 17)
            self.assertNotIn("pharmacy", query.lower())
            self.assertIsInstance(json.loads(params[12]), list)
            self.assertTrue(params[13])
            self.assertIsInstance(json.loads(params[14]), list)
            self.assertIsInstance(json.loads(params[15]), list)
            self.assertTrue(params[16].startswith("images/hospitals/"))

        names = {params[0] for _, params in fake_db.calls}
        self.assertEqual(names, MISSING_HOSPITALS)

    def test_sync_seed_data_invokes_directory_hospital_sync(self):
        class _TransactionDB:
            def transaction(self):
                class _Context:
                    def __enter__(self_inner):
                        return self_inner

                    def __exit__(self_inner, *exc):
                        return False

                return _Context()

            def close(self):
                pass

        fake_db = _TransactionDB()
        with patch.object(seed, "Database") as database_cls, patch.object(
            seed, "seed_specialties"
        ) as specialties, patch.object(
            seed, "seed_doctors"
        ) as doctors, patch.object(
            seed, "seed_trauma_centers"
        ) as trauma, patch.object(
            seed, "seed_directory_hospitals"
        ) as directory:
            database_cls.return_value = fake_db
            seed.sync_seed_data()

        database_cls.ensure_hospital_columns.assert_called_once_with(fake_db)
        specialties.assert_called_once_with(fake_db)
        doctors.assert_called_once_with(fake_db, verbose=False)
        trauma.assert_called_once_with(fake_db, verbose=False)
        directory.assert_called_once_with(fake_db, verbose=False)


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
        "services": json.dumps(["Cardiology", "Emergency"]),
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
        "services": json.dumps([]),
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

    def test_open24_filter_ignores_unrelated_24_in_hours_text(self):
        row = _hospital_row(
            name="Twenty Four Bed Hospital",
            hours_badge="24 beds, Open daily 9:00 AM - 5:00 PM",
            er_hours="24 beds",
        )
        fake_db = _FakeFacilityDB(hospitals=[row])
        with patch("app.models.facility_model.Database", return_value=fake_db):
            unfiltered = FacilityModel().search_hospitals()
            filtered = FacilityModel().search_hospitals(open24=True)

        self.assertEqual(len(unfiltered), 1)
        self.assertIs(unfiltered[0]["open_24_7"], False)
        self.assertEqual(unfiltered[0]["emergency_available"], 0)
        self.assertEqual(filtered, [])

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
        _stub_blueprint("feedback", [("/feedback", "index", "feedback")])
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
            "medicine_reminder",
            [("/medicine-reminder", "index", "medicine-reminder")],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "emergency",
            [
                ("/emergency-contact", "emergency_contact", "emergency-contact"),
                ("/emergency-support", "emergency_support", "emergency-support"),
                ("/emergencyfinder", "emergency_finder", "emergency-finder"),
                ("/emergency-qr", "emergency_qr", "emergency-qr"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint("calendar", [("/calendar", "index", "calendar")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "hospital",
            [
                ("/hospitalprofile", "profile", "hospitalprofile"),
                (
                    "/hospitalprofile/<int:hospital_id>",
                    "profile_by_id",
                    "hospitalprofile",
                ),
            ],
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
                "emergency_available": 1,
                "lat": 27.7175,
                "lng": 85.3455,
            }
        ]
        self.app = create_hospital_search_app(self.model)
        self.client = self.app.test_client()

    def test_page_uses_canonical_model_and_shared_portal_shell(self):
        response = self.client.get(
            "/hospitalsearch",
            query_string={
                "keyword": "om",
                "city": "Kathmandu",
                "open_24_7": "1",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.model.search_hospitals.assert_called_once_with(
            q="om", city="Kathmandu", open24=True
        )
        html = response.get_data(as_text=True)
        for marker in (
            'class="portal-shell"',
            'id="portalMenu"',
            "js/portal-menu.js",
            "js/emergency-finder.js",
            "css/portal.css",
            "css/find-care.css",
            "css/emergency-finder.css",
            'id="finderFilterForm"',
            'action="/hospitalsearch"',
            'name="type" value="hospital"',
            'id="finderSearchInput"',
            'id="finderCitySelect"',
            'id="finderOpen24Checkbox"',
            'value="om"',
            'value="Kathmandu" selected',
            'name="open_24_7" value="1" checked',
            'class="care-picker"',
            'id="careTypePicker"',
            'data-care-type="hospital"',
            'class="page-header"',
            'class="filter-select select-control"',
            "Om Hospital",
            "Research Centre",
            'href="/hospitalprofile/7"',
            "View hospital profile",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)

        for removed in (
            "js/hospitalsearch.js",
            "css/hospitalsearch.css",
            'id="mlHospitals"',
            'id="mlSearchForm"',
        ):
            with self.subTest(removed=removed):
                self.assertNotIn(removed, html)

    def test_standalone_route_is_part_of_map_blueprint(self):
        rules = {rule.rule: rule.endpoint for rule in self.app.url_map.iter_rules()}
        self.assertEqual(rules["/hospitalsearch"], "map.hospital_search")


class HospitalDirectoryAssetTests(unittest.TestCase):
    def setUp(self):
        self.template = (
            ROOT / "app" / "templates" / "find_care.html"
        ).read_text(encoding="utf-8")
        self.controller = (
            ROOT / "app" / "controllers" / "find_care_controller.py"
        ).read_text(encoding="utf-8")
        self.script = (
            ROOT / "app" / "static" / "js" / "emergency-finder.js"
        ).read_text(encoding="utf-8")
        self.styles = "\n".join(
            (ROOT / "app" / "static" / "css" / name).read_text(encoding="utf-8")
            for name in ("find-care.css", "emergency-finder.css")
        )

    def test_template_has_search_filters_detail_and_actions(self):
        for marker in (
            'id="finderFilterForm"',
            'id="finderSearchInput"',
            'id="finderCitySelect"',
            'id="finderOpen24Checkbox"',
            'class="care-picker"',
            'id="list-title"',
            'class="detail-wrap"',
            'data-detail-id=',
            'class="btn-directions"',
            'href="tel:',
            "directions=1",
            "View profile",
            "Reset filters",
            "No {{ result_noun }} found",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.template)

    def test_finder_categories_are_strict_and_keep_pharmacies_in_all(self):
        for token in (
            "FIND_CARE_TYPES = (\"all\", \"hospital\", \"emergency\", \"trauma\")",
            'def _is_trauma(row):',
            'def _is_hospital(row):',
            'def _is_emergency(cls, row):',
            'def _matches_type(cls, row, finder_type):',
            "if finder_type == \"hospital\":",
            "if finder_type == \"emergency\":",
            "if finder_type == \"trauma\":",
            "return True",
        ):
            with self.subTest(token=token):
                self.assertIn(token, self.controller)

        self.assertNotIn("if h.category != 'pharmacy'", self.template)
        self.assertNotIn('category !== "pharmacy"', self.script)
        self.assertNotIn('category !== "trauma"', self.script)

    def test_profile_link_handles_hospitals_trauma_centers_and_pharmacies(self):
        self.assertIn("url_for('hospital.profile_trauma'", self.template)
        self.assertIn("url_for('hospital.profile_by_id'", self.template)
        self.assertIn("if h.is_trauma", self.template)
        self.assertNotIn("if h.category != 'pharmacy'", self.template)
        self.assertIn("View pharmacy profile", self.template)
        self.assertNotIn("/hospitalprofile/{{", self.template)

    def test_search_filters_use_shared_select_control(self):
        self.assertIn(
            'class="filter-select select-control" name="city"', self.template
        )
        self.assertIn(
            'class="filter-select select-control" name="sort"', self.template
        )
        self.assertIn('id="careTypePicker"', self.template)
        self.assertNotIn('name="radius"', self.template)

    def test_location_and_directions_controls(self):
        self.assertIn(
            "url_for('map.facility_map', facility=h.id, directions=1)",
            self.template,
        )
        self.assertIn('id="useLocationBtn"', self.template)
        self.assertIn('class="location-action"', self.template)
        self.assertIn('id="finderLat"', self.template)
        self.assertIn('id="finderLng"', self.template)
        self.assertIn('class="detail-profile-link"', self.template)
        self.assertIn("facility-profile-link", self.template)
        self.assertNotIn("Apply filters", self.template)
        for snippet in (
            "getUserLocation",
            "finderLat",
            "finderLng",
            "requestSubmit",
            "submitFilters",
            'event.key === "Enter"',
            "dataset.detailTarget",
            "dataset.detailId",
            "careTypePicker",
            'event.key === "Escape"',
        ):
            with self.subTest(script=snippet):
                self.assertIn(snippet, self.script)

    def test_styles_include_directory_layout_and_responsive_rules(self):
        for marker in (
            ".care-picker",
            ".care-picker-menu",
            ".finder-toolbar",
            ".finder-head",
            ".finder-head-copy",
            ".finder-live-top",
            ".facility-emergency",
            ".facility-profile-link",
            ".location-action",
            ".detail-profile-link",
            ".detail-actions",
            ".detail.is-active",
            "@media (max-width: 1080px)",
            "@media (max-width: 960px)",
            "@media (max-width: 720px)",
            "@media (max-width: 640px)",
            "prefers-reduced-motion: reduce",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.styles)

    def test_removed_directory_assets_are_not_referenced(self):
        for token in (
            "hospitalsearch.js",
            "hospitalsearch.css",
            "find_care_hospitals.html",
            "find_care_nearby.html",
            "mlHospitals",
        ):
            with self.subTest(token=token):
                self.assertNotIn(token, self.template)
                self.assertNotIn(token, self.controller)
        self.assertFalse(
            (ROOT / "app" / "static" / "js" / "hospitalsearch.js").exists()
        )
        self.assertFalse(
            (ROOT / "app" / "static" / "css" / "hospitalsearch.css").exists()
        )

    def test_homepage_find_hospitals_links_to_directory(self):
        homepage = (
            ROOT / "app" / "templates" / "homepage.html"
        ).read_text(encoding="utf-8")

        self.assertEqual(homepage.count("url_for('map.hospital_search')"), 1)
        self.assertEqual(homepage.count("url_for('map.find_care')"), 1)
        self.assertNotIn("url_for('map.facility_map')", homepage)


if __name__ == "__main__":
    unittest.main()
