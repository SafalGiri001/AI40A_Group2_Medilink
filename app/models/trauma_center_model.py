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
