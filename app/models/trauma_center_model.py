from math import atan2, cos, radians, sin, sqrt

from app.models.base_model import BaseModel
from app.models.database import Database

EARTH_RADIUS_KM = 6371


def haversine_km(lat1, lng1, lat2, lng2):
    """Straight-line distance between two coordinates, in kilometres."""
    d_lat = radians(lat2 - lat1)
    d_lng = radians(lng2 - lng1)
    a = (
        sin(d_lat / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(d_lng / 2) ** 2
    )
    return EARTH_RADIUS_KM * 2 * atan2(sqrt(a), sqrt(1 - a))


class TraumaCenterModel(BaseModel):
    """A trauma center shown on the interactive map."""

    @property
    def table(self):
        """Tell BaseModel which table to use (overrides the abstract one)."""
        return "trauma_centers"

    def get_all(
        self,
        radius_km=None,
        sort="distance",
        latitude=27.7172,
        longitude=85.3240,
    ):
        """Trauma centers shaped for the shared facility-finder cards."""
        facilities = []
        for center in self.find_all(order_by="name"):
            distance_km = haversine_km(
                latitude, longitude, center["latitude"], center["longitude"]
            )
            if radius_km is not None and distance_km > radius_km:
                continue

            is_24_7 = bool(center["emergency_24_7"])
            level = center["trauma_level"] or "Trauma Center"
            tags = [level]
            if is_24_7:
                tags.append("Open 24/7")
            if center["phone"]:
                tags.append(center["phone"])

            services = ["Trauma & emergency care"]
            if is_24_7:
                services.append("24/7 emergency department")

            facilities.append(
                {
                    "hospital_id": None,
                    "id": center["id"],
                    "name": center["name"],
                    "facility_type": "Trauma Center",
                    "address": center["address"],
                    "tags": " · ".join(tags),
                    "entrance": "",
                    "hours_badge": "Open 24/7" if is_24_7 else "Emergency hours",
                    "services": services,
                    "latitude": center["latitude"],
                    "longitude": center["longitude"],
                    "distance_km": distance_km,
                }
            )

        if sort == "name":
            facilities.sort(key=lambda center: center["name"].lower())
        else:
            facilities.sort(key=lambda center: center["distance_km"])

        for index, facility in enumerate(facilities, start=1):
            facility["num"] = index
            facility["drive_mins"] = max(1, round(float(facility["distance_km"]) * 3))
            facility["radio_id"] = f"facility-{facility['id']}"
            facility["detail_id"] = f"detail-{facility['id']}"
        return facilities

    def nearby(self, latitude, longitude):
        """Every trauma center with its distance from a point, nearest first."""
        db = Database()
        centers = db.fetch_all(
            "SELECT id, name, address, latitude, longitude, phone, trauma_level, "
            "emergency_24_7 FROM trauma_centers"
        )
        db.close()

        for center in centers:
            center["distance_km"] = haversine_km(
                latitude, longitude, center["latitude"], center["longitude"]
            )

        return sorted(centers, key=lambda center: center["distance_km"])
