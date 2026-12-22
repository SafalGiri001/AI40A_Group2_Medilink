from math import atan2, cos, radians, sin, sqrt

from app.models import BaseModel, Database
from app.utils import OpeningHours

EARTH_RADIUS_KM = 6371

TRAUMA_CAPABILITY_LABELS = {
    "dedicated_trauma_center": "Dedicated Trauma Center",
    "specialized_trauma_services": "Specialized Trauma Services",
    "general_emergency_trauma": "General Emergency Trauma",
    "orthopedic_trauma": "Orthopedic Trauma",
    "burn_trauma": "Burn Trauma",
    "unverified": "Unverified",
}

VERIFICATION_LABELS = {
    "verified": "Verified",
    "partially_verified": "Partially Verified",
    "unverified": "Unverified",
}

DEDICATED_TRAUMA_CAPABILITY = "dedicated_trauma_center"


class TraumaCenterModel(BaseModel):
    """A trauma center shown on the interactive map."""

    @property
    def table(self):
        """Tell BaseModel which table to use (overrides the abstract one)."""
        return "trauma_centers"

    @staticmethod
    def trauma_facility_tags(capability):
        """Filter tags for a trauma center; general trauma hospitals are also hospitals."""
        capability = (capability or "unverified").strip().lower()
        if capability == DEDICATED_TRAUMA_CAPABILITY:
            return ["trauma"]
        return ["hospital", "trauma"]

    @staticmethod
    def haversine_km(lat1, lng1, lat2, lng2):
        """Straight-line distance between two coordinates, in kilometres."""
        d_lat = radians(lat2 - lat1)
        d_lng = radians(lng2 - lng1)
        a = (
            sin(d_lat / 2) ** 2
            + cos(radians(lat1)) * cos(radians(lat2)) * sin(d_lng / 2) ** 2
        )
        return EARTH_RADIUS_KM * 2 * atan2(sqrt(a), sqrt(1 - a))

    def nearby(self, latitude, longitude):
        """Every trauma center with its distance from a point, nearest first."""
        db = Database()
        try:
            centers = db.fetch_all(
                "SELECT id, name, facility_type, address, city, latitude, longitude, "
                "phone, specialty, trauma_level, trauma_capability, hours_badge, "
                "emergency_available, emergency_24_7, verification_status, "
                "source_url, last_verified FROM trauma_centers"
            )
        finally:
            db.close()

        for center in centers:
            capability = center.get("trauma_capability") or "unverified"
            verification = center.get("verification_status") or "unverified"
            capability_label = TRAUMA_CAPABILITY_LABELS.get(
                capability, TRAUMA_CAPABILITY_LABELS["unverified"]
            )
            center["trauma_capability"] = capability
            center["trauma_capability_label"] = capability_label
            center["tags"] = self.trauma_facility_tags(capability)
            center["trauma_level"] = center.get("trauma_level") or capability_label
            center["verification_status"] = verification
            center["verification_label"] = VERIFICATION_LABELS.get(
                verification, VERIFICATION_LABELS["unverified"]
            )
            center["emergency_available"] = bool(center.get("emergency_available"))
            center["open_now"] = bool(
                center.get("emergency_24_7")
            ) or OpeningHours.is_open_now(
                center.get("hours_badge")
            )
            center["distance_km"] = self.haversine_km(
                latitude, longitude, center["latitude"], center["longitude"]
            )

        return sorted(centers, key=lambda center: center["distance_km"])


trauma_facility_tags = TraumaCenterModel.trauma_facility_tags
haversine_km = TraumaCenterModel.haversine_km
