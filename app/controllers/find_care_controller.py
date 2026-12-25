from datetime import datetime

from flask import render_template, request, url_for

from app.controllers.base_controller import BaseController
from app.models.facility_model import FacilityModel
from app.utils.opening_hours import NEPAL_TZ, is_open_now

FIND_CARE_MODES = ("hospitals", "emergency", "trauma")
MODE_ALIASES = {
    "hospital": "hospitals",
    "hospitals": "hospitals",
    "directory": "hospitals",
    "emergency": "emergency",
    "emergency-finder": "emergency",
    "trauma": "trauma",
    "trauma-centers": "trauma",
}
MODE_PRESETS = {
    "hospitals": {
        "active_page": "hospitals",
        "page_title": "Find Hospitals — MediLink",
        "page_heading": "Find Hospitals, Clinics & Pharmacies",
        "page_subtitle": (
            "Search by name, specialty, city or service, then select a facility "
            "to view its location and contact details."
        ),
        "list_noun": "facility",
    },
    "emergency": {
        "active_page": "emergency_finder",
        "page_title": "Emergency Finder — MediLink",
        "page_heading": "Emergency Finder",
        "page_subtitle": "Find nearby emergency care and get directions quickly.",
        "list_noun": "facility",
    },
    "trauma": {
        "active_page": "hospitals",
        "page_title": "Trauma Centers — MediLink",
        "page_heading": "Trauma Centers",
        "page_subtitle": "Find the nearest trauma centers and emergency hospital support.",
        "list_noun": "trauma center",
    },
}
CITIES = ("Kathmandu", "Lalitpur", "Bhaktapur")


class FindCareController(BaseController):
    """One view/controller for the hospital directory, emergency and trauma finders."""

    def __init__(self, facility_model=None):
        self.facility_model = facility_model or FacilityModel()

    @staticmethod
    def normalize_mode(raw_mode, default="hospitals"):
        mode = MODE_ALIASES.get((raw_mode or "").strip().lower(), default)
        return mode if mode in FIND_CARE_MODES else default

    def _base_context(self, mode, active_page=None):
        preset = MODE_PRESETS[mode]
        if request.endpoint == "map.find_care":
            reset_url = url_for("map.find_care", mode=mode)
        else:
            reset_url = request.path
        return {
            "mode": mode,
            "active_page": active_page or preset["active_page"],
            "page_title": preset["page_title"],
            "page_heading": preset["page_heading"],
            "page_subtitle": preset["page_subtitle"],
            "list_noun": preset["list_noun"],
            "cities": CITIES,
            "page_action": request.path,
            "reset_url": reset_url,
        }

    def render(self, mode=None, default_mode="hospitals", active_page=None):
        mode = self.normalize_mode(mode, default_mode)
        context = self._base_context(mode, active_page=active_page)
        if mode == "hospitals":
            return self._render_directory(context)
        return self._render_nearby(context, mode)

    def _render_directory(self, context):
        keyword = (request.args.get("keyword") or request.args.get("q") or "").strip()
        selected_category = (request.args.get("category") or "").strip().lower()
        selected_city = (request.args.get("city") or "").strip()
        open_24_7 = (request.args.get("open_24_7") or "").strip().lower() in (
            "1",
            "true",
            "yes",
            "on",
        )
        hospitals = self.facility_model.search_hospitals()
        context.update(
            hospitals=hospitals,
            keyword=keyword,
            selected_category=selected_category,
            selected_city=selected_city,
            open_24_7=open_24_7,
        )
        return render_template("find_care.html", **context)

    def _render_nearby(self, context, mode):
        radius = request.args.get("radius", type=int)
        sort = request.args.get("sort", "distance")
        latitude = request.args.get("lat", type=float)
        longitude = request.args.get("lng", type=float)
        valid_latitude = latitude is not None and -90 <= latitude <= 90
        valid_longitude = longitude is not None and -180 <= longitude <= 180
        using_user_location = valid_latitude and valid_longitude
        if not valid_latitude:
            latitude = 27.7172
        if not valid_longitude:
            longitude = 85.3240
        if radius not in (None, 5, 10, 20):
            radius = None
        if sort not in ("distance", "name"):
            sort = "distance"

        hospitals = self.facility_model.get_all(
            radius_km=radius,
            sort=sort,
            latitude=latitude,
            longitude=longitude,
        )
        if mode == "trauma":
            hospitals = [
                hospital
                for hospital in hospitals
                if hospital.get("is_trauma")
                or (hospital.get("facility_type") or "").strip().lower()
                == "trauma center"
            ]
        hospitals = [
            {
                **hospital,
                "open_now": bool(hospital.get("emergency_24_7"))
                or is_open_now(hospital.get("hours_badge") or ""),
            }
            for hospital in hospitals
        ]
        checked_at = datetime.now(NEPAL_TZ).strftime("%I:%M %p").lstrip("0")
        context.update(
            hospitals=hospitals,
            radius=radius,
            sort=sort,
            using_user_location=using_user_location,
            latitude=latitude,
            longitude=longitude,
            open_count=sum(1 for hospital in hospitals if hospital["open_now"]),
            checked_at=checked_at,
        )
        return render_template("find_care.html", **context)
