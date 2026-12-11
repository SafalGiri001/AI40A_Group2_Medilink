import json

from app.models.database import Database


class FacilityModel:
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
