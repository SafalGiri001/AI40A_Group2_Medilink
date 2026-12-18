import json
import re

from app.models.base_model import BaseModel
from app.models.database import Database


class HospitalSearchModel(BaseModel):
    """Hospital search backed by the canonical hospitals and trauma_centers tables."""

    ALLOWED_CITIES = ("Kathmandu", "Bhaktapur", "Lalitpur")

    @property
    def table(self):
        return "hospitals"

    @classmethod
    def search(cls, keyword="", city="", category="", open_24_7=None):
        keyword = (keyword or "").strip()
        city = (city or "").strip()
        category = (category or "").strip().lower()

        entries = []
        db = Database()
        try:
            sql = """
                SELECT id, name, facility_type, city, address, phone, specialty,
                       services, hours_badge, er_hours, tags, latitude, longitude
                FROM hospitals
                WHERE facility_type IN ('hospital', 'pharmacy')
                  AND city IN (%s, %s, %s)
            """
            params = list(cls.ALLOWED_CITIES)

            if keyword:
                like = f"%{keyword}%"
                sql += (
                    " AND (name LIKE %s OR city LIKE %s OR address LIKE %s"
                    " OR specialty LIKE %s OR tags LIKE %s OR services LIKE %s)"
                )
                params.extend([like] * 6)

            if city:
                sql += " AND city = %s"
                params.append(city)

            if open_24_7:
                sql += " AND (hours_badge LIKE %s OR er_hours LIKE %s)"
                params.extend(["%24%", "%24%"])

            sql += " ORDER BY name ASC, id ASC"
            entries.extend(
                (cls._shape(row), "hospital")
                for row in db.fetch_all(sql, tuple(params))
            )

            trauma_sql = """
                SELECT id, name, address, phone, trauma_level, emergency_24_7,
                       latitude, longitude
                FROM trauma_centers
                WHERE 1 = 1
            """
            trauma_params = []
            if keyword:
                like = f"%{keyword}%"
                trauma_sql += (
                    " AND (name LIKE %s OR address LIKE %s OR trauma_level LIKE %s)"
                )
                trauma_params.extend([like] * 3)
            if city:
                trauma_sql += " AND address LIKE %s"
                trauma_params.append(f"%{city}%")
            if open_24_7:
                trauma_sql += " AND emergency_24_7 = 1"
            trauma_sql += " ORDER BY name ASC, id ASC"
            entries.extend(
                (cls._shape_trauma(row), "trauma")
                for row in db.fetch_all(trauma_sql, tuple(trauma_params))
            )
        finally:
            db.close()

        entries.sort(key=lambda entry: (entry[0]["name"] or "").lower())
        if category:
            entries = [
                (facility, source)
                for facility, source in entries
                if facility["category"] == category
            ]

        # The same hospital can exist in both tables; keep the trauma center row.
        deduped = {}
        for facility, source in entries:
            key = (facility.get("name") or "").strip().lower()
            existing = deduped.get(key)
            if existing is None or (source == "trauma" and existing[1] != "trauma"):
                deduped[key] = (facility, source)
        return [facility for facility, _source in deduped.values()]

    @classmethod
    def cities(cls):
        db = Database()
        try:
            rows = db.fetch_all(
                """
                SELECT DISTINCT city
                FROM hospitals
                WHERE facility_type IN ('hospital', 'pharmacy')
                  AND city IN (%s, %s, %s)
                ORDER BY city ASC
                """,
                cls.ALLOWED_CITIES,
            )
        finally:
            db.close()
        return sorted(set(cls.ALLOWED_CITIES) | {row["city"] for row in rows})

    @staticmethod
    def _shape(row):
        name = row.get("name") or ""
        facility_type = (row.get("facility_type") or "hospital").lower()
        specialty = row.get("specialty") or ""
        tags = row.get("tags") or ""
        searchable = f"{name} {tags}".lower()
        is_trauma = "trauma" in searchable and "general" not in name.lower()
        specialty_lower = specialty.lower()
        is_general_specialty = any(
            keyword in specialty_lower
            for keyword in (
                "general",
                "multi-specialty",
                "teaching",
                "tertiary",
                "community",
                "government",
                "police",
                "academy",
            )
        )

        if facility_type == "pharmacy":
            category, label = "pharmacy", "Pharmacy"
        elif facility_type == "trauma" or is_trauma:
            category, label = "trauma", "Trauma Center"
        elif specialty and not is_general_specialty:
            category, label = "specialty", "Specialty Hospital"
        else:
            category, label = "general", "General Hospital"

        hours_text = row.get("hours_badge") or row.get("er_hours") or "Hours not confirmed"
        open_24_7 = (
            "24" in (row.get("hours_badge") or "")
            or "24" in (row.get("er_hours") or "")
        )
        services = HospitalSearchModel._services_text(row.get("services"))
        latitude = row.get("latitude")
        longitude = row.get("longitude")

        return {
            "id": row["id"],
            "name": name,
            "category": category,
            "category_label": label,
            "city": row.get("city") or "",
            "address": row.get("address") or "",
            "phone": row.get("phone") or "",
            "specialty": specialty
            or (
                "Medicines & daily health essentials"
                if category == "pharmacy"
                else "Emergency & trauma care"
                if category == "trauma"
                else "General hospital services"
            ),
            "services_summary": services or "Services not listed yet.",
            "hours_text": hours_text,
            "open_24_7": open_24_7,
            "lat": float(latitude) if latitude is not None else None,
            "lng": float(longitude) if longitude is not None else None,
        }

    @staticmethod
    def _shape_trauma(row):
        name = row.get("name") or ""
        emergency_24_7 = bool(row.get("emergency_24_7"))
        latitude = row.get("latitude")
        longitude = row.get("longitude")
        return {
            "id": f"trauma-{row['id']}",
            "name": name,
            "category": "trauma",
            "category_label": "Trauma Center",
            "city": HospitalSearchModel._city_from_address(row.get("address")),
            "address": row.get("address") or "",
            "phone": row.get("phone") or "",
            "specialty": row.get("trauma_level") or "Emergency & trauma care",
            "services_summary": (
                "24/7 emergency care" if emergency_24_7 else "Emergency care"
            ),
            "hours_text": (
                "Open 24 Hours (Emergency)" if emergency_24_7 else "Emergency hours"
            ),
            "open_24_7": emergency_24_7,
            "lat": float(latitude) if latitude is not None else None,
            "lng": float(longitude) if longitude is not None else None,
        }

    @staticmethod
    def _city_from_address(address):
        tail = (address or "").rsplit(",", 1)[-1]
        return re.sub(r"\s*\d+\s*$", "", tail).strip()

    @staticmethod
    def _services_text(value):
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except (TypeError, ValueError):
                return value.strip()
        if isinstance(value, list):
            return ", ".join(str(item) for item in value if item)
        return ""
