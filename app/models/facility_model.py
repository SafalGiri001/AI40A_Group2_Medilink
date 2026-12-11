import json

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

    def find_all_facilities(self, facility_type=""):
        """Return map-ready facilities, optionally filtered by type."""
        facility_type = (facility_type or "").strip().lower()
        if facility_type not in ("", "all", "hospital", "pharmacy", "trauma"):
            facility_type = ""

        facilities = []
        db = Database()
        try:
            if facility_type in ("", "all", "hospital", "pharmacy"):
                query = (
                    "SELECT id, name, facility_type, address, city, phone, specialty, "
                    "hours_badge, latitude, longitude FROM hospitals"
                )
                params = ()
                if facility_type in ("hospital", "pharmacy"):
                    query += " WHERE facility_type = %s"
                    params = (facility_type,)
                query += " ORDER BY name"
                facilities.extend(
                    self.__hospital_row(row) for row in db.fetch_all(query, params)
                )

            if facility_type in ("", "all", "trauma"):
                facilities.extend(
                    self.__trauma_row(row)
                    for row in db.fetch_all(
                        "SELECT id, name, address, phone, trauma_level, emergency_24_7, "
                        "latitude, longitude FROM trauma_centers ORDER BY name"
                    )
                )
        finally:
            db.close()

        return facilities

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
            "city": "",
            "phone": row["phone"] or "",
            "hours": hours,
            "specialty": row["trauma_level"] or "Trauma & Emergency Care",
            "lat": float(row["latitude"]),
            "lng": float(row["longitude"]),
        }
