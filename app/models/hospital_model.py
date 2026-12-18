import json

from app.models.database import Database


class HospitalModel:
    @staticmethod
    def get_by_id(hospital_id):
        return HospitalModel._fetch(
            "WHERE id = %s",
            (hospital_id,),
        )

    @staticmethod
    def get_default():
        return HospitalModel._fetch(
            "ORDER BY id ASC LIMIT 1",
            (),
        )

    @staticmethod
    def _fetch(where_clause, params):
        db = Database()
        try:
            hospital = db.fetch_one(
                f"""
                SELECT id, name, facility_type, address, city, latitude,
                       longitude, overview, phone, emergency_phone,
                       opd_hours, er_hours, specialty, tags, hours_badge,
                       services AS services_json,
                       departments AS departments_json,
                       facilities AS facilities_json
                FROM hospitals
                {where_clause}
                """,
                params,
            )
        finally:
            db.close()

        if hospital:
            hospital["departments"] = HospitalModel._decode_json(
                hospital["departments_json"]
            )
            hospital["facilities"] = HospitalModel._decode_json(
                hospital["facilities_json"]
            )
            hospital["services"] = HospitalModel._decode_json(
                hospital["services_json"]
            )
        return hospital

    @staticmethod
    def _decode_json(value):
        if isinstance(value, str):
            return json.loads(value)
        return value or []
