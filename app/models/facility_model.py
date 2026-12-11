from app.models.base_model import BaseModel
from app.models.database import Database


TYPE_LABELS = {
    "hospital": "Hospital",
    "pharmacy": "Pharmacy",
    "trauma": "Trauma Center",
}


class FacilityModel(BaseModel):
    """Healthcare facilities for the map: hospitals, pharmacies and trauma centers."""

    @property
    def table(self):
        """Tell BaseModel which table to use (overrides the abstract one)."""
        return "hospitals"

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
