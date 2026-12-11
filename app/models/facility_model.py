import json

from app.models.database import Database


class FacilityModel:
    @staticmethod
    def get_all(radius_km=None, sort="distance"):
        query = """
            SELECT id AS hospital_id, id, name, facility_type, address,
                   city, distance_km, drive_mins, tags, entrance,
                   hours_badge, services AS services_json
            FROM hospitals
        """
        params = []

        if radius_km is not None:
            query += " WHERE distance_km <= %s"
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
            facility["services"] = FacilityModel._decode_json(
                facility["services_json"]
            )
        return facilities

    @staticmethod
    def _decode_json(value):
        if isinstance(value, str):
            return json.loads(value)
        return value or []
