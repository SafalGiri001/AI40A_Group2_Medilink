from app.models.base_model import BaseModel
from app.models.database import Database


def _to_float(value):
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class FacilityModel(BaseModel):
    """Model for querying healthcare facilities from the facilities table."""

    allowed_columns = [
        "id",
        "name",
        "type",
        "type_label",
        "address",
        "phone",
        "hours",
        "specialty",
        "lat",
        "lng",
        "created_at",
    ]

    @property
    def table(self):
        return "facilities"

    def search_hospitals(self, q="", category="", city="", open24=False):
        tbl = self._identifier(self.table)
        conditions = ["`type` IN ('hospital', 'trauma', 'clinic')"]
        params = []

        q_clean = (q or "").strip()
        if q_clean:
            like = f"%{q_clean}%"
            conditions.append(
                "(`name` LIKE %s OR `address` LIKE %s OR `specialty` LIKE %s OR `type_label` LIKE %s)"
            )
            params.extend([like, like, like, like])

        cat_clean = (category or "").strip().lower()
        if cat_clean and cat_clean != "all":
            if cat_clean == "trauma":
                conditions.append("`type` = 'trauma'")
            elif cat_clean == "specialty":
                conditions.append("(`type` = 'clinic' OR LOWER(COALESCE(`specialty`, '')) LIKE %s)")
                params.append("%specialty%")
            elif cat_clean == "general":
                conditions.append("`type` = 'hospital'")

        city_clean = (city or "").strip()
        if city_clean and city_clean.lower() != "all":
            conditions.append("`address` LIKE %s")
            params.append(f"%{city_clean}%")

        if open24:
            conditions.append("COALESCE(`hours`, '') LIKE %s")
            params.append("%24%")

        sql = (
            f"SELECT `id`, `name`, `type`, `type_label`, `address`, `phone`, "
            f"`hours`, `specialty`, `lat`, `lng` "
            f"FROM {tbl} WHERE {' AND '.join(conditions)} ORDER BY `name` ASC"
        )

        db = Database()
        try:
            rows = db.fetch_all(sql, tuple(params))
        finally:
            db.close()

        hospitals = []
        for row in rows:
            hours_str = row.get("hours") or ""
            is_24 = "24" in hours_str.lower()
            raw_type = (row.get("type") or "hospital").lower()
            mapped_cat = (
                "trauma"
                if raw_type == "trauma"
                else "specialty"
                if raw_type == "clinic"
                else "general"
            )
            hospitals.append(
                {
                    "id": row["id"],
                    "name": row.get("name") or "",
                    "category": mapped_cat,
                    "categoryLabel": row.get("type_label") or mapped_cat.title(),
                    "specialty": row.get("specialty") or "General Medicine",
                    "services_summary": hours_str,
                    "city": row.get("address") or "",
                    "address": row.get("address") or "",
                    "phone": row.get("phone") or "",
                    "hours_text": hours_str or ("Open 24 Hours" if is_24 else "Scheduled Hours"),
                    "emergency_available": 1 if (is_24 or raw_type == "trauma") else 0,
                    "lat": _to_float(row.get("lat")),
                    "lng": _to_float(row.get("lng")),
                }
            )
        return hospitals