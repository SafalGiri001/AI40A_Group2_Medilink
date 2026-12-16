import json
import re

from app.models.base_model import BaseModel
from app.models.database import Database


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
        query = """
            SELECT id AS hospital_id, id, name, facility_type, address, city,
                   tags, entrance, hours_badge, services AS services_json,
                   (
                       6371 * ACOS(
                           COS(RADIANS(%s)) * COS(RADIANS(latitude))
                           * COS(RADIANS(longitude) - RADIANS(%s))
                           + SIN(RADIANS(%s)) * SIN(RADIANS(latitude))
                       )
                   ) AS distance_km
            FROM hospitals
        """
        params = [latitude, longitude, latitude]

        if radius_km is not None:
            query += " HAVING distance_km <= %s"
            params.append(radius_km)

        if sort == "name":
            query += " ORDER BY name ASC"
        else:
            query += " ORDER BY distance_km ASC, name ASC"

        db = Database()
        try:
            facilities = db.fetch_all(query, tuple(params))
        finally:
            db.close()

        for index, facility in enumerate(facilities, start=1):
            facility["num"] = index
            facility["radio_id"] = f"facility-{facility['hospital_id']}"
            facility["detail_id"] = f"detail-{facility['hospital_id']}"
            facility["drive_mins"] = max(
                1,
                round(float(facility["distance_km"]) * 3),
            )
            facility["services"] = FacilityModel._decode_json(
                facility["services_json"]
            )
        return facilities

    @staticmethod
    def _decode_json(value):
        if isinstance(value, str):
            return json.loads(value)
        return value or []

    def find_all_facilities(self, facility_type="", city=""):
        """Return map-ready facilities, optionally filtered by type and city."""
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
                    self.__hospital_row(row) for row in db.fetch_all(query, tuple(params))
                )

            if facility_type in ("", "all", "trauma"):
                trauma_query = (
                    "SELECT id, name, address, phone, trauma_level, emergency_24_7, "
                    "latitude, longitude FROM trauma_centers"
                )
                trauma_params = ()
                if city:
                    trauma_query += " WHERE address LIKE %s"
                    trauma_params = (f"%{city}%",)
                trauma_query += " ORDER BY name"
                facilities.extend(
                    self.__trauma_row(row)
                    for row in db.fetch_all(trauma_query, trauma_params)
                )
        finally:
            db.close()

        return facilities

    def search_hospitals(self, q="", category="", city="", open24=False):
        """US16 — hospital directory search across hospitals and trauma centers."""
        q = (q or "").strip()
        category = (category or "").strip().lower()
        city = (city or "").strip()
        results = []

        db = Database()
        try:
            if category in ("", "all", "general", "specialty"):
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

                results.extend(
                    self.__hospital_search_row(row)
                    for row in db.fetch_all(
                        "SELECT id, name, address, city, phone, specialty, hours_badge, "
                        "er_hours, services, latitude, longitude FROM hospitals WHERE "
                        + " AND ".join(conditions)
                        + " ORDER BY name",
                        tuple(params),
                    )
                )

            if category in ("", "all", "trauma"):
                conditions = ["1 = 1"]
                params = []
                if q:
                    like = f"%{q}%"
                    conditions.append(
                        "(name LIKE %s OR address LIKE %s OR trauma_level LIKE %s)"
                    )
                    params.extend([like] * 3)
                if city and city.lower() != "all":
                    conditions.append("address LIKE %s")
                    params.append(f"%{city}%")
                if open24:
                    conditions.append("emergency_24_7 = 1")

                results.extend(
                    self.__trauma_search_row(row)
                    for row in db.fetch_all(
                        "SELECT id, name, address, phone, trauma_level, emergency_24_7, "
                        "latitude, longitude FROM trauma_centers WHERE "
                        + " AND ".join(conditions)
                        + " ORDER BY name",
                        tuple(params),
                    )
                )
        finally:
            db.close()

        results.sort(key=lambda facility: facility["name"])
        return results

    @staticmethod
    def __hospital_row(row):
        """Convert a hospitals row into the shape map.js expects."""
        facility_type = row["facility_type"] or "hospital"
        return {
            "id": f"{facility_type}-{row['id']}",
            "name": row["name"],
            "type": facility_type,
            "typeLabel": TYPE_LABELS.get(facility_type, "Facility"),
            "address": row["address"],
            "city": row["city"] or "",
            "phone": row["phone"] or "",
            "hours": row["hours_badge"] or "",
            "specialty": row["specialty"] or "",
            "lat": float(row["latitude"]),
            "lng": float(row["longitude"]),
        }

    @staticmethod
    def __trauma_row(row):
        """Convert a trauma_centers row into the shape map.js expects."""
        hours = "Open 24 Hours (Emergency)" if row["emergency_24_7"] else "Emergency hours"
        return {
            "id": f"trauma-{row['id']}",
            "name": row["name"],
            "type": "trauma",
            "typeLabel": TYPE_LABELS["trauma"],
            "address": row["address"],
            "city": FacilityModel.__city_from_address(row["address"]),
            "phone": row["phone"] or "",
            "hours": hours,
            "specialty": row["trauma_level"] or "Trauma & Emergency Care",
            "lat": float(row["latitude"]),
            "lng": float(row["longitude"]),
        }

    @staticmethod
    def __hospital_search_row(row):
        """Shape a hospitals row for the hospital directory search payload."""
        specialty = row["specialty"] or ""
        category = "specialty" if specialty else "general"
        hours_badge = row["hours_badge"] or ""
        er_hours = row["er_hours"] or ""
        is_24 = "24" in hours_badge or "24" in er_hours
        services = FacilityModel._decode_json(row["services"])
        services_summary = ", ".join(
            service if isinstance(service, str) else service.get("name", "")
            for service in services
        )
        return {
            "id": f"hospital-{row['id']}",
            "name": row["name"],
            "category": category,
            "categoryLabel": TYPE_LABELS["hospital"]
            if category == "general"
            else "Specialty Hospital",
            "specialty": specialty or "General Medicine",
            "services_summary": services_summary or hours_badge,
            "city": row["city"] or "",
            "address": row["address"] or "",
            "phone": row["phone"] or "",
            "hours_text": hours_badge or (er_hours if is_24 else "Scheduled Hours"),
            "emergency_available": 1 if is_24 else 0,
            "lat": float(row["latitude"]),
            "lng": float(row["longitude"]),
        }

    @staticmethod
    def __trauma_search_row(row):
        """Shape a trauma_centers row for the hospital directory search payload."""
        hours_text = (
            "Open 24 Hours (Emergency)"
            if row["emergency_24_7"]
            else "Emergency hours"
        )
        return {
            "id": f"trauma-{row['id']}",
            "name": row["name"],
            "category": "trauma",
            "categoryLabel": TYPE_LABELS["trauma"],
            "specialty": row["trauma_level"] or "Trauma & Emergency Care",
            "services_summary": hours_text,
            "city": FacilityModel.__city_from_address(row["address"]),
            "address": row["address"] or "",
            "phone": row["phone"] or "",
            "hours_text": hours_text,
            "emergency_available": 1 if row["emergency_24_7"] else 0,
            "lat": float(row["latitude"]),
            "lng": float(row["longitude"]),
        }

    @staticmethod
    def __city_from_address(address):
        tail = (address or "").rsplit(",", 1)[-1]
        return re.sub(r"\s*\d+\s*$", "", tail).strip()

