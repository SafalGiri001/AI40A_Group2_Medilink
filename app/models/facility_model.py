import json
import re
from datetime import date

from app.models.base_model import BaseModel
from app.models.database import Database
from app.models.trauma_center_model import (
    TRAUMA_CAPABILITY_LABELS,
    VERIFICATION_LABELS,
    trauma_facility_tags,
)
from app.utils.opening_hours import is_open_24_hours, is_open_now


TYPE_LABELS = {
    "hospital": "Hospital",
    "pharmacy": "Pharmacy",
    "trauma": "Trauma Center",
}


class FacilityModel(BaseModel):
    """Healthcare facilities for the map and the hospital finder."""

    @property
    def table(self):
        return "hospitals"

    @staticmethod
    def get_all(
        radius_km=None,
        sort="distance",
        latitude=27.7172,
        longitude=85.3240,
    ):
        distance_sql = """
            6371 * ACOS(
                LEAST(1.0, GREATEST(-1.0,
                    COS(RADIANS(%s)) * COS(RADIANS(latitude))
                    * COS(RADIANS(longitude) - RADIANS(%s))
                    + SIN(RADIANS(%s)) * SIN(RADIANS(latitude))
                ))
            )
        """
        hospital_query = f"""
            SELECT id AS hospital_id, id, name, facility_type, address, city,
                   COALESCE(NULLIF(emergency_phone, ''), phone) AS phone,
                   tags, entrance, hours_badge, services AS services_json,
                   {distance_sql} AS distance_km
            FROM hospitals
            WHERE facility_type = 'hospital'
        """
        trauma_query = f"""
            SELECT id, name, facility_type, address, city, phone, specialty,
                   trauma_level, trauma_capability, hours_badge,
                   emergency_available, emergency_24_7, verification_status,
                   source_url, last_verified, latitude, longitude,
                   {distance_sql} AS distance_km
            FROM trauma_centers
        """
        params = (latitude, longitude, latitude)

        db = Database()
        try:
            hospital_rows = [dict(row) for row in db.fetch_all(hospital_query, params)]
            trauma_rows = [dict(row) for row in db.fetch_all(trauma_query, params)]
        finally:
            db.close()

        facilities = []
        for hospital in hospital_rows:
            hospital["services"] = FacilityModel._decode_json(
                hospital.pop("services_json", None)
            )
            hospital["distance_km"] = float(hospital.get("distance_km") or 0)
            hospital["is_trauma"] = False
            facilities.append(hospital)

        for trauma in trauma_rows:
            capability = trauma.get("trauma_capability") or "unverified"
            capability_label = TRAUMA_CAPABILITY_LABELS.get(capability, "Unverified")
            verification = trauma.get("verification_status") or "unverified"
            verification_label = VERIFICATION_LABELS.get(verification, "Unverified")
            tags = trauma_facility_tags(capability)
            emergency_24_7 = bool(trauma.get("emergency_24_7"))
            emergency_available = bool(trauma.get("emergency_available"))
            hours = trauma.get("hours_badge") or (
                "Open 24 Hours (Emergency)"
                if emergency_24_7
                else "Emergency hours"
            )
            services = [capability_label]
            if emergency_24_7:
                services.append("24/7 Emergency Care")
            elif emergency_available:
                services.append("Emergency Department")
            tag_labels = []
            if "hospital" in tags:
                tag_labels.append("Hospital")
            if "trauma" in tags:
                tag_labels.append("Trauma Center")
            tag_labels.append(verification_label)
            facilities.append(
                {
                    "id": f"trauma-{trauma['id']}",
                    "hospital_id": None,
                    "trauma_id": trauma["id"],
                    "name": trauma["name"],
                    "facility_type": "Trauma Center",
                    "address": trauma.get("address") or "",
                    "city": trauma.get("city") or "",
                    "phone": trauma.get("phone") or "",
                    "tags": " · ".join(tag_labels),
                    "entrance": "Emergency department",
                    "hours_badge": hours,
                    "services": services,
                    "distance_km": float(trauma.get("distance_km") or 0),
                    "is_trauma": True,
                    "emergency_24_7": emergency_24_7,
                }
            )

        deduped = {}
        for facility in facilities:
            if radius_km is not None and facility["distance_km"] > radius_km:
                continue
            key = (facility.get("name") or "").strip().lower()
            existing = deduped.get(key)
            if existing is None or (
                facility.get("is_trauma") and not existing.get("is_trauma")
            ):
                deduped[key] = facility

        facilities = list(deduped.values())
        if sort == "name":
            facilities.sort(key=lambda facility: (facility["name"] or "").lower())
        else:
            facilities.sort(
                key=lambda facility: (
                    facility["distance_km"],
                    (facility["name"] or "").lower(),
                )
            )

        for index, facility in enumerate(facilities, start=1):
            facility["num"] = index
            token = (
                f"trauma-{facility['trauma_id']}"
                if facility["is_trauma"]
                else facility["hospital_id"]
            )
            facility["radio_id"] = f"facility-{token}"
            facility["detail_id"] = f"detail-{token}"
            facility["drive_mins"] = max(
                1,
                round(float(facility["distance_km"]) * 3),
            )
        return facilities

    @staticmethod
    def _decode_json(value):
        if isinstance(value, str):
            return json.loads(value)
        return value or []

    def find_all_facilities(
        self, facility_type="", city="", q="", open_now=False, now=None
    ):
        """Return map-ready facilities filtered by type, city, text and open status."""
        facility_type = (facility_type or "").strip().lower()
        if facility_type not in ("", "all", "hospital", "pharmacy", "trauma"):
            facility_type = ""

        allowed_cities = {
            "kathmandu": "Kathmandu",
            "bhaktapur": "Bhaktapur",
            "lalitpur": "Lalitpur",
        }
        city = allowed_cities.get((city or "").strip().lower(), "")

        facilities = []
        db = Database()
        try:
            if facility_type in ("", "all", "hospital", "pharmacy"):
                query = (
                    "SELECT id, name, facility_type, address, city, phone, specialty, "
                    "hours_badge, latitude, longitude FROM hospitals"
                )
                conditions = []
                params = []
                if facility_type in ("hospital", "pharmacy"):
                    conditions.append("facility_type = %s")
                    params.append(facility_type)
                if city:
                    conditions.append("city = %s")
                    params.append(city)
                if conditions:
                    query += " WHERE " + " AND ".join(conditions)
                query += " ORDER BY name"
                facilities.extend(
                    self.__hospital_row(row, now)
                    for row in db.fetch_all(query, tuple(params))
                )

            if facility_type in ("", "all", "trauma", "hospital"):
                trauma_query = (
                    "SELECT id, name, facility_type, address, city, phone, specialty, "
                    "trauma_level, trauma_capability, hours_badge, emergency_available, "
                    "emergency_24_7, verification_status, source_url, last_verified, "
                    "latitude, longitude FROM trauma_centers"
                )
                trauma_params = ()
                if city:
                    trauma_query += " WHERE (city = %s OR address LIKE %s)"
                    trauma_params = (city, f"%{city}%")
                trauma_query += " ORDER BY name"
                for row in db.fetch_all(trauma_query, trauma_params):
                    facility = self.__trauma_row(row, now)
                    if facility_type == "hospital" and "hospital" not in facility["tags"]:
                        continue
                    facilities.append(facility)
        finally:
            db.close()

        needle = (q or "").strip().lower()
        results = []
        for facility in facilities:
            if needle:
                haystack = " ".join(
                    str(facility.get(field) or "")
                    for field in ("name", "address", "city", "specialty", "typeLabel")
                ).lower()
                if needle not in haystack:
                    continue
            if open_now and not facility.get("openNow"):
                continue
            results.append(facility)

        # Hospitals and trauma centers overlap; keep the verified trauma record.
        deduped = {}
        for facility in results:
            key = (facility.get("name") or "").strip().lower()
            existing = deduped.get(key)
            if existing is None or (
                facility.get("type") == "trauma" and existing.get("type") != "trauma"
            ):
                deduped[key] = facility
        return list(deduped.values())

    def search_hospitals(self, q="", category="", city="", open24=False):
        """US16 — directory search across hospitals, pharmacies and trauma centers."""
        q = (q or "").strip()
        category = (category or "").strip().lower()
        city = (city or "").strip()
        results = []

        def fetch_hospital_rows(facility_type, conditions, params):
            query = (
                "SELECT id, name, facility_type, address, city, phone, specialty, "
                "hours_badge, er_hours, services, latitude, longitude FROM hospitals WHERE "
                + " AND ".join(conditions)
                + " ORDER BY name"
            )
            return [
                self.__hospital_search_row(row)
                for row in db.fetch_all(query, tuple(params))
            ]

        db = Database()
        try:
            if category in ("", "all", "hospital", "general", "specialty"):
                conditions = ["facility_type = 'hospital'"]
                params = []
                if q:
                    like = f"%{q}%"
                    conditions.append(
                        "(name LIKE %s OR address LIKE %s OR specialty LIKE %s OR city LIKE %s)"
                    )
                    params.extend([like] * 4)
                if category == "specialty":
                    conditions.append("specialty IS NOT NULL AND specialty <> ''")
                elif category == "general":
                    conditions.append("(specialty IS NULL OR specialty = '')")
                if city and city.lower() != "all":
                    conditions.append("city LIKE %s")
                    params.append(f"%{city}%")
                if open24:
                    conditions.append("(hours_badge LIKE %s OR er_hours LIKE %s)")
                    params.extend(["%24%", "%24%"])

                hospital_rows = fetch_hospital_rows("hospital", conditions, params)
                if open24:
                    hospital_rows = [
                        facility
                        for facility in hospital_rows
                        if facility["open_24_7"]
                    ]
                results.extend(hospital_rows)

            if category in ("", "all", "pharmacy"):
                conditions = ["facility_type = 'pharmacy'"]
                params = []
                if q:
                    like = f"%{q}%"
                    conditions.append(
                        "(name LIKE %s OR address LIKE %s OR specialty LIKE %s OR city LIKE %s)"
                    )
                    params.extend([like] * 4)
                if city and city.lower() != "all":
                    conditions.append("city LIKE %s")
                    params.append(f"%{city}%")
                if open24:
                    conditions.append("(hours_badge LIKE %s OR er_hours LIKE %s)")
                    params.extend(["%24%", "%24%"])

                pharmacy_rows = fetch_hospital_rows("pharmacy", conditions, params)
                if open24:
                    pharmacy_rows = [
                        facility
                        for facility in pharmacy_rows
                        if facility["open_24_7"]
                    ]
                results.extend(pharmacy_rows)

            if category in ("", "all", "trauma", "hospital"):
                conditions = ["1 = 1"]
                params = []
                if q:
                    like = f"%{q}%"
                    conditions.append(
                        "(name LIKE %s OR address LIKE %s OR city LIKE %s "
                        "OR specialty LIKE %s OR trauma_level LIKE %s)"
                    )
                    params.extend([like] * 5)
                if city and city.lower() != "all":
                    conditions.append("(city LIKE %s OR address LIKE %s)")
                    params.extend([f"%{city}%", f"%{city}%"])
                if open24:
                    conditions.append("emergency_24_7 = 1")

                trauma_results = [
                    self.__trauma_search_row(row)
                    for row in db.fetch_all(
                        "SELECT id, name, facility_type, address, city, phone, specialty, "
                        "trauma_level, trauma_capability, hours_badge, emergency_available, "
                        "emergency_24_7, verification_status, source_url, last_verified, "
                        "latitude, longitude FROM trauma_centers WHERE "
                        + " AND ".join(conditions)
                        + " ORDER BY name",
                        tuple(params),
                    )
                ]
                if category == "hospital":
                    trauma_results = [
                        facility
                        for facility in trauma_results
                        if "hospital" in facility["tags"]
                    ]
                results.extend(trauma_results)
        finally:
            db.close()

        results.sort(key=lambda facility: facility["name"])
        # The same hospital can exist in both tables; keep the verified trauma row.
        deduped = {}
        for facility in results:
            key = (facility.get("name") or "").strip().lower()
            existing = deduped.get(key)
            if existing is None or (
                facility.get("category") == "trauma"
                and existing.get("category") != "trauma"
            ):
                deduped[key] = facility
        return sorted(deduped.values(), key=lambda facility: facility["name"])

    @staticmethod
    def __hospital_row(row, now=None):
        """Convert a hospitals row into the shape map.js expects."""
        facility_type = row["facility_type"] or "hospital"
        return {
            "id": f"{facility_type}-{row['id']}",
            "name": row["name"],
            "type": facility_type,
            "typeLabel": TYPE_LABELS.get(facility_type, "Facility"),
            "tags": [facility_type],
            "address": row["address"],
            "city": row["city"] or "",
            "phone": row["phone"] or "",
            "hours": row["hours_badge"] or "",
            "specialty": row["specialty"] or "",
            "openNow": is_open_now(row["hours_badge"], now),
            "lat": float(row["latitude"]),
            "lng": float(row["longitude"]),
        }

    @staticmethod
    def __trauma_row(row, now=None):
        """Convert a trauma_centers row into the shape map.js expects."""
        capability = row.get("trauma_capability") or "unverified"
        capability_label = TRAUMA_CAPABILITY_LABELS.get(capability, "Unverified")
        verification = row.get("verification_status") or "unverified"
        hours = row.get("hours_badge") or (
            "Open 24 Hours (Emergency)" if row.get("emergency_24_7") else "Emergency hours"
        )
        city = (row.get("city") or "").strip() or FacilityModel.__city_from_address(
            row.get("address")
        )
        return {
            "id": f"trauma-{row['id']}",
            "name": row["name"],
            "facilityType": row.get("facility_type") or "hospital",
            "type": "trauma",
            "typeLabel": TYPE_LABELS["trauma"],
            "tags": trauma_facility_tags(capability),
            "address": row.get("address"),
            "city": city,
            "phone": row.get("phone") or "",
            "hours": hours,
            "hoursBadge": row.get("hours_badge") or hours,
            "specialty": row.get("specialty")
            or row.get("trauma_level")
            or "Trauma & Emergency Care",
            "traumaLevel": row.get("trauma_level") or capability_label,
            "traumaCapability": capability,
            "traumaCapabilityLabel": capability_label,
            "emergency247": bool(row.get("emergency_24_7")),
            "emergencyAvailable": bool(row.get("emergency_available")),
            "openNow": bool(row.get("emergency_24_7")) or is_open_now(hours, now),
            "verificationStatus": verification,
            "verificationLabel": VERIFICATION_LABELS.get(
                verification, VERIFICATION_LABELS["unverified"]
            ),
            "sourceUrl": row.get("source_url") or "",
            "lastVerified": row.get("last_verified") or "",
            "lat": float(row["latitude"]),
            "lng": float(row["longitude"]),
        }

    @staticmethod
    def __hospital_search_row(row):
        """Shape a hospitals row for the hospital directory search payload."""
        facility_type = (row.get("facility_type") or "hospital").strip().lower()
        specialty = row["specialty"] or ""
        if facility_type == "pharmacy":
            category = "pharmacy"
            category_label = TYPE_LABELS["pharmacy"]
            tags = ["pharmacy"]
        else:
            category = "specialty" if specialty else "general"
            category_label = (
                TYPE_LABELS["hospital"]
                if category == "general"
                else "Specialty Hospital"
            )
            tags = ["hospital"] + (["specialty"] if category == "specialty" else [])
        hours_badge = row["hours_badge"] or ""
        er_hours = row["er_hours"] or ""
        is_24 = is_open_24_hours(hours_badge) or is_open_24_hours(er_hours)
        services = FacilityModel._decode_json(row["services"])
        services_summary = ", ".join(
            service if isinstance(service, str) else service.get("name", "")
            for service in services
        )
        return {
            "id": f"hospital-{row['id']}",
            "name": row["name"],
            "category": category,
            "categoryLabel": category_label,
            "category_label": category_label,
            "tags": tags,
            "specialty": specialty or "General Medicine",
            "services_summary": services_summary or hours_badge,
            "city": row["city"] or "",
            "address": row["address"] or "",
            "phone": row["phone"] or "",
            "hours_text": hours_badge or (er_hours if is_24 else "Scheduled Hours"),
            "emergency_available": 1 if is_24 else 0,
            "open_24_7": is_24,
            "lat": float(row["latitude"]),
            "lng": float(row["longitude"]),
        }

    @staticmethod
    def __trauma_search_row(row):
        """Shape a trauma_centers row for the hospital directory search payload."""
        capability = row.get("trauma_capability") or "unverified"
        capability_label = TRAUMA_CAPABILITY_LABELS.get(capability, "Unverified")
        verification = row.get("verification_status") or "unverified"
        is_24_7 = bool(row.get("emergency_24_7"))
        hours_text = row.get("hours_badge") or (
            "Open 24 Hours (Emergency)" if is_24_7 else "Emergency hours"
        )
        city = (row.get("city") or "").strip() or FacilityModel.__city_from_address(
            row.get("address")
        )
        return {
            "id": f"trauma-{row['id']}",
            "name": row["name"],
            "facility_type": row.get("facility_type") or "hospital",
            "category": "trauma",
            "categoryLabel": TYPE_LABELS["trauma"],
            "tags": trauma_facility_tags(capability),
            "specialty": row.get("specialty")
            or row.get("trauma_level")
            or "Trauma & Emergency Care",
            "services_summary": "",
            "city": city,
            "address": row.get("address") or "",
            "phone": row.get("phone") or "",
            "hours_text": hours_text,
            "hours_badge": row.get("hours_badge") or hours_text,
            "emergency_available": 1 if is_24_7 else 0,
            "emergency_24_7": 1 if is_24_7 else 0,
            "open_24_7": is_24_7,
            "emergency_available_flag": bool(row.get("emergency_available")),
            "trauma_level": row.get("trauma_level") or capability_label,
            "trauma_capability": capability,
            "trauma_capability_label": capability_label,
            "verification_status": verification,
            "verification_label": VERIFICATION_LABELS.get(
                verification, VERIFICATION_LABELS["unverified"]
            ),
            "source_url": row.get("source_url") or "",
            "last_verified": row.get("last_verified") or "",
            "lat": float(row["latitude"]),
            "lng": float(row["longitude"]),
        }

    @staticmethod
    def _parse_record_key(record_key):
        match = re.fullmatch(
            r"(hospital|pharmacy|trauma)-(\d+)", (record_key or "").strip()
        )
        if not match:
            return None, None
        return match.group(1), int(match.group(2))

    @staticmethod
    def _clean_services(value):
        if isinstance(value, list):
            items = value
        else:
            items = re.split(r"[,\n]", value or "")
        cleaned = []
        for item in items:
            service = str(item).strip()
            if service and service not in cleaned:
                cleaned.append(service)
        return cleaned

    @staticmethod
    def _required_text(data, field, label, limit):
        value = str(data.get(field) or "").strip()
        if not value:
            return None, f"{label} is required."
        if len(value) > limit:
            return None, f"{label} must be {limit} characters or fewer."
        return value, None

    @staticmethod
    def _coords(data):
        try:
            latitude = float(data.get("latitude"))
            longitude = float(data.get("longitude"))
        except (TypeError, ValueError):
            return None, None, "Latitude and longitude must be valid numbers."
        if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            return None, None, "Latitude or longitude is outside the valid range."
        return latitude, longitude, None

    def admin_get_facility(self, record_key):
        kind, record_id = self._parse_record_key(record_key)
        if not kind:
            return None

        db = Database()
        try:
            if kind == "trauma":
                row = db.fetch_one(
                    "SELECT id, name, address, city, phone, specialty, latitude, "
                    "longitude, hours_badge, trauma_level, trauma_capability, "
                    "emergency_available, emergency_24_7, verification_status, "
                    "source_url, last_verified FROM trauma_centers WHERE id = %s",
                    (record_id,),
                )
                if not row:
                    return None
                row = dict(row)
                capability = row.get("trauma_capability") or "unverified"
                return {
                    "kind": "trauma",
                    "record_key": f"trauma-{row['id']}",
                    "name": row.get("name") or "",
                    "facility_type": "trauma",
                    "address": row.get("address") or "",
                    "city": row.get("city") or "",
                    "phone": row.get("phone") or "",
                    "specialty": row.get("specialty") or "",
                    "latitude": row.get("latitude") or "",
                    "longitude": row.get("longitude") or "",
                    "hours_badge": row.get("hours_badge") or "Open 24 hours",
                    "er_hours": "",
                    "services": "",
                    "trauma_level": row.get("trauma_level") or capability,
                    "trauma_capability": capability,
                    "verification_status": row.get("verification_status")
                    or "unverified",
                    "emergency_available": bool(row.get("emergency_available")),
                    "emergency_24_7": bool(row.get("emergency_24_7")),
                    "source_url": row.get("source_url") or "",
                    "last_verified": row.get("last_verified") or "",
                }

            row = db.fetch_one(
                "SELECT id, name, facility_type, address, city, phone, specialty, "
                "latitude, longitude, hours_badge, er_hours, services "
                "FROM hospitals WHERE id = %s",
                (record_id,),
            )
            if not row:
                return None
            row = dict(row)
            facility_type = (row.get("facility_type") or "hospital").lower()
            if facility_type not in ("hospital", "pharmacy"):
                facility_type = "hospital"
            services = self._decode_json(row.get("services"))
            return {
                "kind": "facility",
                "record_key": f"{facility_type}-{row['id']}",
                "name": row.get("name") or "",
                "facility_type": facility_type,
                "address": row.get("address") or "",
                "city": row.get("city") or "",
                "phone": row.get("phone") or "",
                "specialty": row.get("specialty") or "",
                "latitude": row.get("latitude") or "",
                "longitude": row.get("longitude") or "",
                "hours_badge": row.get("hours_badge") or "Open 24 hours",
                "er_hours": row.get("er_hours") or "",
                "services": ", ".join(
                    service if isinstance(service, str) else service.get("name", "")
                    for service in services
                ),
                "trauma_level": "",
                "trauma_capability": "unverified",
                "verification_status": "unverified",
                "emergency_available": False,
                "emergency_24_7": False,
                "source_url": "",
                "last_verified": "",
            }
        finally:
            db.close()

    def admin_save_facility(self, record_key, data):
        kind, record_id = self._parse_record_key(record_key)
        form_kind = (data.get("form_kind") or "").strip().lower()
        if record_key and not kind:
            return None, "Invalid facility record."
        if kind == "trauma" or (not kind and form_kind == "trauma"):
            return self._save_trauma(record_id, data)
        return self._save_hospital(record_id, data)

    def _save_hospital(self, record_id, data):
        facility_type = (data.get("facility_type") or "hospital").strip().lower()
        if facility_type not in ("hospital", "pharmacy"):
            return None, "Facility type must be hospital or pharmacy."

        name, error = self._required_text(data, "name", "Facility name", 150)
        if error:
            return None, error
        address, error = self._required_text(data, "address", "Address", 255)
        if error:
            return None, error
        city, error = self._required_text(data, "city", "City", 100)
        if error:
            return None, error
        hours_badge, error = self._required_text(data, "hours_badge", "Hours", 100)
        if error:
            return None, error

        latitude, longitude, error = self._coords(data)
        if error:
            return None, error

        phone = str(data.get("phone") or "").strip() or None
        specialty = str(data.get("specialty") or "").strip() or None
        er_hours = str(data.get("er_hours") or "").strip() or None
        if phone and len(phone) > 30:
            return None, "Phone must be 30 characters or fewer."
        if specialty and len(specialty) > 255:
            return None, "Specialty must be 255 characters or fewer."
        if er_hours and len(er_hours) > 150:
            return None, "Emergency hours must be 150 characters or fewer."
        services_json = json.dumps(self._clean_services(data.get("services")))

        db = Database()
        try:
            duplicate = db.fetch_one(
                "SELECT id FROM hospitals WHERE name = %s", (name,)
            )
            if duplicate and (record_id is None or duplicate["id"] != record_id):
                return None, "A facility with that name already exists."

            if record_id is not None:
                existing = db.fetch_one(
                    "SELECT id FROM hospitals WHERE id = %s", (record_id,)
                )
                if not existing:
                    return None, "Facility not found."
                db.execute(
                    "UPDATE hospitals SET name = %s, facility_type = %s, "
                    "address = %s, city = %s, phone = %s, specialty = %s, "
                    "latitude = %s, longitude = %s, hours_badge = %s, "
                    "er_hours = %s, services = %s WHERE id = %s",
                    (
                        name,
                        facility_type,
                        address,
                        city,
                        phone,
                        specialty,
                        latitude,
                        longitude,
                        hours_badge,
                        er_hours,
                        services_json,
                        record_id,
                    ),
                )
                saved_id = record_id
            else:
                saved_id = db.execute(
                    "INSERT INTO hospitals "
                    "(name, facility_type, address, city, phone, specialty, "
                    "latitude, longitude, hours_badge, er_hours, services) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        name,
                        facility_type,
                        address,
                        city,
                        phone,
                        specialty,
                        latitude,
                        longitude,
                        hours_badge,
                        er_hours,
                        services_json,
                    ),
                )
            return f"{facility_type}-{saved_id}", None
        finally:
            db.close()

    def _save_trauma(self, record_id, data):
        name, error = self._required_text(data, "name", "Facility name", 160)
        if error:
            return None, error
        address, error = self._required_text(data, "address", "Address", 255)
        if error:
            return None, error
        city, error = self._required_text(data, "city", "City", 80)
        if error:
            return None, error

        latitude, longitude, error = self._coords(data)
        if error:
            return None, error

        capability = (data.get("trauma_capability") or "unverified").strip()
        if capability not in TRAUMA_CAPABILITY_LABELS:
            return None, "Choose a valid trauma capability."
        verification = (data.get("verification_status") or "unverified").strip()
        if verification not in VERIFICATION_LABELS:
            return None, "Choose a valid verification status."

        emergency_available = (
            "1"
            if str(data.get("emergency_available") or "").strip().lower()
            in ("1", "true", "on", "yes")
            else "0"
        )
        emergency_24_7 = (
            "1"
            if str(data.get("emergency_24_7") or "").strip().lower()
            in ("1", "true", "on", "yes")
            else "0"
        )
        hours_badge = str(data.get("hours_badge") or "").strip()
        if not hours_badge:
            hours_badge = "Open 24 hours" if emergency_24_7 == "1" else "Emergency hours"
        if len(hours_badge) > 80:
            return None, "Hours must be 80 characters or fewer."

        phone = str(data.get("phone") or "").strip() or None
        specialty = str(data.get("specialty") or "").strip() or None
        trauma_level = str(data.get("trauma_level") or "").strip() or None
        source_url = str(data.get("source_url") or "").strip() or None
        last_verified = str(data.get("last_verified") or "").strip() or None
        if phone and len(phone) > 40:
            return None, "Phone must be 40 characters or fewer."
        if specialty and len(specialty) > 255:
            return None, "Specialty must be 255 characters or fewer."
        if trauma_level and len(trauma_level) > 40:
            return None, "Trauma level must be 40 characters or fewer."
        if source_url and not source_url.lower().startswith(("http://", "https://")):
            return None, "Source URL must start with http:// or https://."
        if source_url and len(source_url) > 500:
            return None, "Source URL must be 500 characters or fewer."
        if last_verified:
            try:
                date.fromisoformat(last_verified)
            except ValueError:
                return None, "Last verified must be a valid date (YYYY-MM-DD)."

        db = Database()
        try:
            duplicate = db.fetch_one(
                "SELECT id FROM trauma_centers WHERE name = %s", (name,)
            )
            if duplicate and (record_id is None or duplicate["id"] != record_id):
                return None, "A trauma center with that name already exists."

            if record_id is not None:
                existing = db.fetch_one(
                    "SELECT id FROM trauma_centers WHERE id = %s", (record_id,)
                )
                if not existing:
                    return None, "Trauma center not found."
                db.execute(
                    "UPDATE trauma_centers SET name = %s, facility_type = 'hospital', "
                    "address = %s, city = %s, latitude = %s, longitude = %s, "
                    "phone = %s, specialty = %s, trauma_level = %s, "
                    "trauma_capability = %s, hours_badge = %s, "
                    "emergency_available = %s, emergency_24_7 = %s, "
                    "verification_status = %s, source_url = %s, last_verified = %s "
                    "WHERE id = %s",
                    (
                        name,
                        address,
                        city,
                        latitude,
                        longitude,
                        phone,
                        specialty,
                        trauma_level,
                        capability,
                        hours_badge,
                        emergency_available,
                        emergency_24_7,
                        verification,
                        source_url,
                        last_verified,
                        record_id,
                    ),
                )
                saved_id = record_id
            else:
                saved_id = db.execute(
                    "INSERT INTO trauma_centers "
                    "(name, facility_type, address, city, latitude, longitude, "
                    "phone, specialty, trauma_level, trauma_capability, hours_badge, "
                    "emergency_available, emergency_24_7, verification_status, "
                    "source_url, last_verified) "
                    "VALUES (%s, 'hospital', %s, %s, %s, %s, %s, %s, %s, %s, %s, "
                    "%s, %s, %s, %s, %s)",
                    (
                        name,
                        address,
                        city,
                        latitude,
                        longitude,
                        phone,
                        specialty,
                        trauma_level,
                        capability,
                        hours_badge,
                        emergency_available,
                        emergency_24_7,
                        verification,
                        source_url,
                        last_verified,
                    ),
                )
            return f"trauma-{saved_id}", None
        finally:
            db.close()

    def admin_delete_facility(self, record_key):
        kind, record_id = self._parse_record_key(record_key)
        if not kind:
            return "Invalid facility record."

        db = Database()
        try:
            if kind == "trauma":
                table = "trauma_centers"
            else:
                table = "hospitals"
            existing = db.fetch_one(
                f"SELECT id FROM {table} WHERE id = %s", (record_id,)
            )
            if not existing:
                return "Facility not found."
            db.execute(f"DELETE FROM {table} WHERE id = %s", (record_id,))
            return None
        finally:
            db.close()

    @staticmethod
    def __city_from_address(address):
        tail = (address or "").rsplit(",", 1)[-1]
        return re.sub(r"\s*\d+\s*$", "", tail).strip()

