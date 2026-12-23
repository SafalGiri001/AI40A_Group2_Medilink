import json

from app.models.database import Database
from app.models.trauma_center_model import (
    TRAUMA_CAPABILITY_LABELS,
    VERIFICATION_LABELS,
    trauma_facility_tags,
)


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
            "WHERE COALESCE(facility_type, '') <> 'pharmacy' ORDER BY id ASC LIMIT 1",
            (),
        )

    @staticmethod
    def get_trauma_by_id(trauma_id):
        db = Database()
        try:
            row = db.fetch_one(
                """
                SELECT id, name, facility_type, address, city, phone, specialty,
                       trauma_level, trauma_capability, hours_badge,
                       emergency_available, emergency_24_7, verification_status,
                       source_url, last_verified
                FROM trauma_centers
                WHERE id = %s
                """,
                (trauma_id,),
            )
        finally:
            db.close()

        if not row:
            return None

        capability = row.get("trauma_capability") or "unverified"
        capability_label = TRAUMA_CAPABILITY_LABELS.get(capability, "Unverified")
        verification = row.get("verification_status") or "unverified"
        verification_label = VERIFICATION_LABELS.get(verification, "Unverified")
        tags = trauma_facility_tags(capability)
        is_emergency = bool(row.get("emergency_available") or row.get("emergency_24_7"))
        hours = row.get("hours_badge") or (
            "Open 24 Hours (Emergency)" if row.get("emergency_24_7") else "Emergency hours"
        )

        services = [capability_label]
        if row.get("emergency_24_7"):
            services.append("24/7 Emergency Care")
        elif row.get("emergency_available"):
            services.append("Emergency Department")

        tag_labels = []
        if "hospital" in tags:
            tag_labels.append("Hospital")
        if "trauma" in tags:
            tag_labels.append("Trauma Center")
        tag_labels.append(verification_label)

        return {
            "id": row["id"],
            "name": row["name"],
            "facility_type": row.get("facility_type") or "hospital",
            "is_trauma": True,
            "address": row.get("address") or "",
            "city": row.get("city") or "",
            "overview": row.get("specialty") or capability_label,
            "specialty": row.get("specialty")
            or row.get("trauma_level")
            or capability_label,
            "tags": " · ".join(tag_labels),
            "services": services,
            "phone": row.get("phone") or "",
            "emergency_phone": (row.get("phone") or "") if is_emergency else None,
            "opd_hours": "",
            "er_hours": hours if is_emergency else "",
            "departments": [],
            "facilities": [],
        }

    @staticmethod
    def _fetch(where_clause, params):
        db = Database()
        try:
            hospital = db.fetch_one(
                f"""
                SELECT id, name, facility_type, address, city, latitude,
                       longitude, overview, phone, emergency_phone,
                       hours_badge, opd_hours, er_hours, photo, specialty,
                       tags, services AS services_json,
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
            hospital["services"] = HospitalModel._decode_json(
                hospital.pop("services_json", None)
            )
            hospital["departments"] = HospitalModel._decode_json(
                hospital["departments_json"]
            )
            hospital["facilities"] = HospitalModel._decode_json(
                hospital["facilities_json"]
            )
        return hospital

    @staticmethod
    def _decode_json(value):
        if isinstance(value, str):
            return json.loads(value)
        return value or []
