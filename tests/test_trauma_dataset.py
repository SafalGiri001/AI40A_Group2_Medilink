import datetime
import unittest
from unittest.mock import patch

import seed
from app.models.facility_model import FacilityModel
from app.models.trauma_center_model import TraumaCenterModel

REQUIRED_FIELDS = {
    "name",
    "facility_type",
    "address",
    "city",
    "phone",
    "specialty",
    "latitude",
    "longitude",
    "hours_badge",
    "trauma_capability",
    "emergency_available",
    "emergency_24_7",
    "verification_status",
    "source_url",
    "last_verified",
}

ALLOWED_CAPABILITIES = {
    "dedicated_trauma_center",
    "specialized_trauma_services",
    "general_emergency_trauma",
    "orthopedic_trauma",
    "burn_trauma",
    "unverified",
}

ALLOWED_STATUSES = {"verified", "partially_verified", "unverified"}


class TraumaDatasetTests(unittest.TestCase):
    def test_dataset_contains_required_fields_and_valid_values(self):
        facilities = seed.TRAUMA_HOSPITALS
        self.assertEqual(len(facilities), 28)
        self.assertEqual(len({item["name"] for item in facilities}), 28)

        for item in facilities:
            with self.subTest(facility=item.get("name")):
                self.assertEqual(set(item), REQUIRED_FIELDS)
                self.assertEqual(item["facility_type"], "hospital")
                self.assertIn(item["city"], {"Kathmandu", "Lalitpur", "Bhaktapur"})
                self.assertTrue(item["address"].strip())
                self.assertTrue(item["phone"].startswith("+977-01-"))
                self.assertTrue(item["specialty"].strip())
                self.assertEqual(item["hours_badge"], "Open 24 hours")
                self.assertIn(item["trauma_capability"], ALLOWED_CAPABILITIES)
                self.assertIn(item["verification_status"], ALLOWED_STATUSES)
                self.assertIs(item["emergency_available"], True)
                self.assertIs(item["emergency_24_7"], True)
                self.assertTrue(item["source_url"].startswith("https://"))
                datetime.date.fromisoformat(item["last_verified"])
                self.assertGreaterEqual(item["latitude"], 27.6)
                self.assertLessEqual(item["latitude"], 27.8)
                self.assertGreaterEqual(item["longitude"], 85.2)
                self.assertLessEqual(item["longitude"], 85.5)

    def test_dataset_counts_by_city_capability_and_status(self):
        facilities = seed.TRAUMA_HOSPITALS

        def counts(field):
            totals = {}
            for item in facilities:
                totals[item[field]] = totals.get(item[field], 0) + 1
            return totals

        self.assertEqual(
            counts("city"), {"Kathmandu": 14, "Lalitpur": 7, "Bhaktapur": 7}
        )
        self.assertEqual(
            counts("trauma_capability"),
            {
                "dedicated_trauma_center": 1,
                "specialized_trauma_services": 9,
                "general_emergency_trauma": 14,
                "orthopedic_trauma": 2,
                "burn_trauma": 2,
            },
        )
        self.assertEqual(
            counts("verification_status"),
            {"verified": 24, "partially_verified": 4},
        )
        self.assertEqual(
            {
                item["name"]
                for item in facilities
                if item["verification_status"] == "partially_verified"
            },
            {
                "Civil Service Hospital of Nepal",
                "Bhaktapur Hospital",
                "KMC Hospital - Duwakot",
                "Khwopa Hospital",
            },
        )

    def test_general_emergency_hospitals_are_not_labelled_dedicated_trauma_centers(self):
        dedicated = [
            item["name"]
            for item in seed.TRAUMA_HOSPITALS
            if item["trauma_capability"] == "dedicated_trauma_center"
        ]
        self.assertEqual(dedicated, ["National Trauma Center"])


class _FakeSeedDB:
    def __init__(self):
        self.calls = []
        self.closed = False

    def execute(self, query, params=None):
        self.calls.append((query, params))
        return 1

    def close(self):
        self.closed = True


class TraumaSeedTests(unittest.TestCase):
    def test_seed_trauma_centers_uses_parameterized_upsert_and_removes_legacy_names(self):
        fake_db = _FakeSeedDB()
        with patch.object(seed.Database, "ensure_trauma_centers_schema") as ensure:
            seed.seed_trauma_centers(db=fake_db, verbose=False)

        ensure.assert_called_once_with(fake_db)
        delete_calls = [
            call for call in fake_db.calls if call[0].startswith("DELETE FROM trauma_centers")
        ]
        self.assertEqual(len(delete_calls), 1)
        delete_query, delete_params = delete_calls[0]
        self.assertEqual(delete_query.count("%s"), 10)
        self.assertNotIn("Kirtipur Hospital Trauma Unit", delete_query)
        self.assertIn("Kirtipur Hospital Trauma Unit", delete_params)
        self.assertNotIn("National Trauma Center", delete_params)

        insert_calls = [
            call for call in fake_db.calls if call[0].startswith("INSERT INTO trauma_centers")
        ]
        self.assertEqual(len(insert_calls), 28)
        for query, params in insert_calls:
            self.assertEqual(query.count("%s"), 16)
            self.assertEqual(len(params), 16)
            self.assertIn("ON DUPLICATE KEY UPDATE", query)
            self.assertIn("verification_status = new.verification_status", query)
            self.assertIn("source_url = new.source_url", query)
            self.assertIn("last_verified = new.last_verified", query)
            for item in seed.TRAUMA_HOSPITALS:
                self.assertNotIn(item["name"], query)
                self.assertNotIn(item["source_url"], query)

        inserted_names = {params[0] for _, params in insert_calls}
        self.assertEqual(inserted_names, {item["name"] for item in seed.TRAUMA_HOSPITALS})

        by_name = {params[0]: params for _, params in insert_calls}
        khwopa = by_name["Khwopa Hospital"]
        self.assertEqual(khwopa[3], "Bhaktapur")
        self.assertEqual(khwopa[9], "general_emergency_trauma")
        self.assertEqual(khwopa[10], "Open 24 hours")
        self.assertEqual(khwopa[11], 1)
        self.assertEqual(khwopa[12], 1)
        self.assertEqual(khwopa[13], "partially_verified")

    def test_remove_non_sample_rows_uses_current_dataset_names(self):
        fake_db = _FakeSeedDB()
        seed._remove_non_sample_rows(fake_db)
        trauma_delete = [
            call
            for call in fake_db.calls
            if call[0].startswith("DELETE FROM trauma_centers")
        ]
        self.assertEqual(len(trauma_delete), 1)
        self.assertEqual(
            trauma_delete[0][1],
            tuple(item["name"] for item in seed.TRAUMA_HOSPITALS),
        )


class _FakeModelDB:
    def __init__(self, rows):
        self.rows = rows
        self.queries = []
        self.closed = False

    def fetch_all(self, query, params=None):
        self.queries.append((query, params))
        return self.rows

    def close(self):
        self.closed = True


class _QueryAwareFacilityDB:
    def __init__(self, hospitals=None, trauma=None):
        self.hospitals = hospitals or []
        self.trauma = trauma or []
        self.queries = []
        self.closed = False

    def fetch_all(self, query, params=None):
        self.queries.append((query, params))
        if "FROM hospitals" in query:
            rows = [dict(row) for row in self.hospitals]
            if "facility_type = %s" in query and params:
                rows = [row for row in rows if row.get("facility_type") == params[0]]
            return rows
        return [dict(row) for row in self.trauma]

    def close(self):
        self.closed = True


def _trauma_db_row(**overrides):
    row = {
        "id": 24,
        "name": "Khwopa Hospital",
        "facility_type": "hospital",
        "address": "Chyamasingh-9, Bhaktapur",
        "city": "Bhaktapur",
        "phone": "+977-01-6610317",
        "specialty": "Municipal hospital with 24/7 emergency casualty care",
        "trauma_level": "General Emergency Trauma",
        "trauma_capability": "general_emergency_trauma",
        "hours_badge": "Open 24 hours",
        "emergency_available": 1,
        "emergency_24_7": 1,
        "verification_status": "partially_verified",
        "source_url": "https://www.bhaktapur.com/directory/khwopa-hospital/",
        "last_verified": "2026-12-16",
        "latitude": 27.673737,
        "longitude": 85.438984,
    }
    row.update(overrides)
    return row


class TraumaModelTests(unittest.TestCase):
    def test_nearby_adds_distance_labels_and_sorts_nearest_first(self):
        far = _trauma_db_row(
            id=1,
            name="Far Hospital",
            latitude=27.72,
            longitude=85.45,
            trauma_capability="burn_trauma",
            verification_status="verified",
        )
        near = _trauma_db_row()
        fake_db = _FakeModelDB([far, near])
        with patch("app.models.trauma_center_model.Database", return_value=fake_db):
            centers = TraumaCenterModel().nearby(27.673737, 85.438984)

        self.assertTrue(fake_db.closed)
        self.assertEqual([c["name"] for c in centers], ["Khwopa Hospital", "Far Hospital"])
        self.assertLess(centers[0]["distance_km"], centers[1]["distance_km"])
        self.assertEqual(centers[0]["trauma_capability_label"], "General Emergency Trauma")
        self.assertEqual(centers[0]["verification_label"], "Partially Verified")
        self.assertIs(centers[0]["emergency_available"], True)
        self.assertEqual(centers[1]["trauma_capability_label"], "Burn Trauma")
        self.assertEqual(centers[1]["verification_label"], "Verified")
        self.assertIn("facility_type", centers[0])
        self.assertIn("source_url", centers[0])
        self.assertIn("last_verified", centers[0])
        self.assertEqual(centers[0]["tags"], ["hospital", "trauma"])

    def test_dedicated_trauma_center_only_gets_the_trauma_tag(self):
        general = _trauma_db_row()
        dedicated = _trauma_db_row(
            id=1,
            name="National Trauma Center",
            trauma_capability="dedicated_trauma_center",
        )
        fake_db = _FakeModelDB([general, dedicated])
        with patch("app.models.trauma_center_model.Database", return_value=fake_db):
            centers = TraumaCenterModel().nearby(27.673737, 85.438984)

        by_name = {center["name"]: center for center in centers}
        self.assertEqual(by_name["Khwopa Hospital"]["tags"], ["hospital", "trauma"])
        self.assertEqual(by_name["National Trauma Center"]["tags"], ["trauma"])

    def test_hospital_filter_includes_general_trauma_centers_only(self):
        pharmacy = {
            "id": 1,
            "name": "Everest Pharmacy",
            "facility_type": "pharmacy",
            "address": "Baneshwor, Kathmandu",
            "city": "Kathmandu",
            "phone": "+977-01-1111111",
            "specialty": "Pharmacy",
            "hours_badge": "Open 24 hours",
            "latitude": 27.689,
            "longitude": 85.343,
        }
        hospital = {
            "id": 2,
            "name": "Norvic International Hospital",
            "facility_type": "hospital",
            "address": "Thapathali, Kathmandu",
            "city": "Kathmandu",
            "phone": "+977-01-4258554",
            "specialty": "Multi-specialty hospital",
            "hours_badge": "Open 24 hours",
            "latitude": 27.693,
            "longitude": 85.316,
        }
        general = _trauma_db_row()
        dedicated = _trauma_db_row(
            id=25,
            name="National Trauma Center",
            trauma_capability="dedicated_trauma_center",
        )
        fake_db = _QueryAwareFacilityDB(
            hospitals=[pharmacy, hospital], trauma=[general, dedicated]
        )
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel().find_all_facilities("hospital")

        by_name = {facility["name"]: facility for facility in results}
        self.assertIn("Norvic International Hospital", by_name)
        self.assertIn("Khwopa Hospital", by_name)
        self.assertNotIn("National Trauma Center", by_name)
        self.assertNotIn("Everest Pharmacy", by_name)
        self.assertEqual(by_name["Khwopa Hospital"]["tags"], ["hospital", "trauma"])
        self.assertEqual(by_name["Norvic International Hospital"]["tags"], ["hospital"])

    def test_trauma_filter_keeps_dedicated_and_general_trauma_centers(self):
        general = _trauma_db_row()
        dedicated = _trauma_db_row(
            id=25,
            name="National Trauma Center",
            trauma_capability="dedicated_trauma_center",
        )
        fake_db = _QueryAwareFacilityDB(trauma=[general, dedicated])
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel().find_all_facilities("trauma")

        self.assertEqual(
            {facility["name"] for facility in results},
            {"Khwopa Hospital", "National Trauma Center"},
        )

    def test_directory_hospital_category_includes_general_trauma_centers_only(self):
        general = _trauma_db_row()
        dedicated = _trauma_db_row(
            id=25,
            name="National Trauma Center",
            trauma_capability="dedicated_trauma_center",
        )
        fake_db = _QueryAwareFacilityDB(trauma=[general, dedicated])
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel().search_hospitals(category="hospital")

        by_name = {facility["name"]: facility for facility in results}
        self.assertIn("Khwopa Hospital", by_name)
        self.assertNotIn("National Trauma Center", by_name)
        self.assertEqual(by_name["Khwopa Hospital"]["tags"], ["hospital", "trauma"])

    def test_facility_map_rows_expose_city_capability_and_verification(self):
        fake_db = _FakeModelDB([_trauma_db_row()])
        with patch("app.models.facility_model.Database", return_value=fake_db):
            facilities = FacilityModel().find_all_facilities("trauma", "Bhaktapur")

        self.assertTrue(fake_db.closed)
        query, params = fake_db.queries[0]
        self.assertIn("(city = %s OR address LIKE %s)", query)
        self.assertEqual(params, ("Bhaktapur", "%Bhaktapur%"))
        self.assertEqual(len(facilities), 1)
        facility = facilities[0]
        self.assertEqual(facility["type"], "trauma")
        self.assertEqual(facility["city"], "Bhaktapur")
        self.assertEqual(facility["hours"], "Open 24 hours")
        self.assertEqual(facility["specialty"], _trauma_db_row()["specialty"])
        self.assertEqual(facility["traumaLevel"], "General Emergency Trauma")
        self.assertEqual(facility["traumaCapability"], "general_emergency_trauma")
        self.assertEqual(facility["traumaCapabilityLabel"], "General Emergency Trauma")
        self.assertIs(facility["emergency247"], True)
        self.assertIs(facility["emergencyAvailable"], True)
        self.assertEqual(facility["verificationStatus"], "partially_verified")
        self.assertEqual(facility["verificationLabel"], "Partially Verified")
        self.assertTrue(facility["sourceUrl"].startswith("https://"))
        self.assertEqual(facility["lastVerified"], "2026-12-16")
        self.assertEqual(facility["tags"], ["hospital", "trauma"])

    def test_trauma_search_supports_specialty_query_city_and_open24(self):
        fake_db = _FakeModelDB([_trauma_db_row()])
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel().search_hospitals(
                q="burn", category="trauma", city="Bhaktapur", open24=True
            )

        query, params = fake_db.queries[0]
        self.assertIn("specialty LIKE %s", query)
        self.assertIn("(city LIKE %s OR address LIKE %s)", query)
        self.assertIn("emergency_24_7 = 1", query)
        self.assertEqual(params, ("%burn%",) * 5 + ("%Bhaktapur%", "%Bhaktapur%"))
        self.assertEqual(len(results), 1)
        result = results[0]
        self.assertEqual(result["category"], "trauma")
        self.assertEqual(result["city"], "Bhaktapur")
        self.assertEqual(result["hours_text"], "Open 24 hours")
        self.assertEqual(result["emergency_available"], 1)
        self.assertEqual(result["verification_status"], "partially_verified")
        self.assertEqual(result["verification_label"], "Partially Verified")
        self.assertEqual(result["trauma_capability"], "general_emergency_trauma")
        self.assertEqual(result["trauma_capability_label"], "General Emergency Trauma")
        self.assertEqual(result["last_verified"], "2026-12-16")
        self.assertEqual(result["tags"], ["hospital", "trauma"])


if __name__ == "__main__":
    unittest.main()
