import math
import re
from datetime import datetime
from urllib.parse import urlencode

from flask import render_template, request

from app.controllers.base_controller import BaseController
from app.models.facility_model import FacilityModel
from app.utils.opening_hours import NEPAL_TZ, is_open_now

FIND_CARE_TYPES = ("all", "hospital", "emergency", "trauma")
TYPE_ALIASES = {
    "all": "all",
    "all-facilities": "all",
    "hospital": "hospital",
    "hospitals": "hospital",
    "directory": "hospital",
    "emergency": "emergency",
    "emergency-finder": "emergency",
    "trauma": "trauma",
    "trauma-center": "trauma",
    "trauma-centers": "trauma",
}
TYPE_PRESETS = {
    "all": {
        "label": "All",
        "hint": "Every facility in one list",
        "icon": "layout-grid",
        "badge_label": "Healthcare Directory",
        "badge_icon": "stethoscope",
        "page_title": "Find Care — MediLink",
        "page_heading": "Find Care",
        "page_subtitle": (
            "Search hospitals, emergency services, trauma centers and pharmacies "
            "across the Kathmandu Valley from one place."
        ),
        "search_placeholder": "Search facilities by name, specialty, or location...",
        "noun": "facility",
        "noun_plural": "facilities",
    },
    "hospital": {
        "label": "Find Hospital",
        "hint": "General & specialty hospitals",
        "icon": "building-2",
        "badge_label": "Hospitals",
        "badge_icon": "building-2",
        "page_title": "Hospitals — MediLink",
        "page_heading": "Hospitals",
        "page_subtitle": (
            "Search hospitals by name, specialty, city or open status, then "
            "select one to view its location and contact details."
        ),
        "search_placeholder": "Search hospitals by name, specialty, or location...",
        "noun": "hospital",
        "noun_plural": "hospitals",
    },
    "emergency": {
        "label": "Emergency Finder",
        "hint": "Emergency-ready care nearby",
        "icon": "siren",
        "badge_label": "Emergency Care",
        "badge_icon": "siren",
        "page_title": "Emergency Care — MediLink",
        "page_heading": "Emergency Finder",
        "page_subtitle": "Find nearby emergency-ready care and get directions quickly.",
        "search_placeholder": "Search emergency facilities by name or location...",
        "noun": "emergency facility",
        "noun_plural": "emergency facilities",
    },
    "trauma": {
        "label": "Trauma Center",
        "hint": "Dedicated trauma care",
        "icon": "heart-pulse",
        "badge_label": "Trauma Centers",
        "badge_icon": "heart-pulse",
        "page_title": "Trauma Centers — MediLink",
        "page_heading": "Trauma Centers",
        "page_subtitle": "Find the nearest trauma centers and emergency hospital support.",
        "search_placeholder": "Search trauma centers by name, level, or location...",
        "noun": "trauma center",
        "noun_plural": "trauma centers",
    },
}
CITIES = ("Kathmandu", "Lalitpur", "Bhaktapur")
DEFAULT_LATITUDE = 27.7172
DEFAULT_LONGITUDE = 85.3240


class FindCareController(BaseController):
    """One finder for hospitals, emergency care, trauma centers and all facilities."""

    def __init__(self, facility_model=None):
        self.facility_model = facility_model or FacilityModel()

    @staticmethod
    def normalize_type(raw_type, default="all"):
        key = (raw_type or "").strip().lower()
        if not key:
            return default if default in FIND_CARE_TYPES else "all"
        finder_type = TYPE_ALIASES.get(key, default)
        return finder_type if finder_type in FIND_CARE_TYPES else "all"

    @staticmethod
    def _distance_km(latitude, longitude, target_latitude, target_longitude):
        radius = 6371.0
        lat1 = math.radians(latitude)
        lat2 = math.radians(target_latitude)
        delta_lat = math.radians(target_latitude - latitude)
        delta_lng = math.radians(target_longitude - longitude)
        a = (
            math.sin(delta_lat / 2) ** 2
            + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lng / 2) ** 2
        )
        return 2 * radius * math.asin(math.sqrt(min(1.0, max(0.0, a))))

    @staticmethod
    def _is_trauma(row):
        return (row.get("category") or "").strip().lower() == "trauma"

    @staticmethod
    def _is_hospital(row):
        return (row.get("category") or "").strip().lower() in (
            "general",
            "specialty",
        )

    @classmethod
    def _is_emergency(cls, row):
        if cls._is_trauma(row):
            return bool(
                row.get("emergency_available")
                or row.get("emergency_available_flag")
                or row.get("emergency_24_7")
            )
        if cls._is_hospital(row):
            return bool(
                row.get("emergency_available") or row.get("emergency_24_7")
            )
        return False

    @classmethod
    def _matches_type(cls, row, finder_type):
        if finder_type == "hospital":
            return cls._is_hospital(row)
        if finder_type == "emergency":
            return cls._is_emergency(row)
        if finder_type == "trauma":
            return cls._is_trauma(row)
        return True

    @staticmethod
    def _record_id(row):
        match = re.search(
            r"^(?:hospital|trauma|pharmacy)-(\d+)$",
            str(row.get("id") or ""),
        )
        if match:
            return int(match.group(1))
        return row.get("hospital_id") or row.get("trauma_id")

    @staticmethod
    def _services(row):
        if (row.get("category") or "").strip().lower() == "trauma":
            services = [
                row.get("trauma_level")
                or row.get("specialty")
                or "Trauma & Emergency Care"
            ]
            emergency = (
                "24/7 Emergency Care"
                if row.get("emergency_24_7")
                else "Emergency Department"
            )
            if emergency not in services:
                services.append(emergency)
            return services

        summary = row.get("services_summary") or row.get("specialty") or ""
        if isinstance(summary, list):
            return [str(item).strip() for item in summary if str(item).strip()]
        return [item.strip() for item in str(summary).split(",") if item.strip()]

    @classmethod
    def _facility_view(cls, row, distance_km):
        category = (row.get("category") or "").strip().lower()
        is_trauma = cls._is_trauma(row)
        is_emergency = cls._is_emergency(row)
        hours = row.get("hours_text") or row.get("hours") or ""
        open_now = bool(row.get("emergency_24_7")) or is_open_now(hours)
        if not open_now and is_trauma:
            open_now = bool(row.get("emergency_available_flag"))

        services = cls._services(row)
        services_text = ", ".join(services) or hours
        identifier = str(row.get("id") or "")
        token = identifier or f"{category}-{cls._record_id(row)}"
        return {
            **row,
            "category": category,
            "is_trauma": is_trauma,
            "is_emergency": is_emergency,
            "record_id": cls._record_id(row),
            "category_label": row.get("category_label")
            or row.get("categoryLabel")
            or "Facility",
            "hours_text": hours,
            "open_now": open_now,
            "distance_km": distance_km,
            "drive_mins": max(1, round(distance_km * 3)) if distance_km is not None else None,
            "services": services,
            "services_text": services_text,
            "radio_id": f"facility-{token}",
            "detail_id": f"detail-{token}",
        }

    @staticmethod
    def _tab_url(
        finder_type,
        keyword,
        city,
        open_24_7,
        radius,
        sort,
        using_user_location,
        latitude,
        longitude,
    ):
        params = [("type", finder_type)]
        if keyword:
            params.append(("q", keyword))
        if city:
            params.append(("city", city))
        if open_24_7:
            params.append(("open_24_7", "1"))
        if radius:
            params.append(("radius", radius))
        if sort and sort != "distance":
            params.append(("sort", sort))
        if using_user_location:
            params.append(("lat", latitude))
            params.append(("lng", longitude))
        return "/find-care?" + urlencode(params)

    def render(
        self,
        finder_type=None,
        default_type="all",
        active_page="find_care",
    ):
        raw_type = (
            finder_type
            if finder_type is not None
            else request.args.get("type") or request.args.get("mode")
        )
        selected_type = self.normalize_type(raw_type, default_type)
        preset = TYPE_PRESETS[selected_type]

        keyword = (request.args.get("q") or request.args.get("keyword") or "").strip()
        selected_city = (request.args.get("city") or "").strip()
        selected_city = next(
            (city for city in CITIES if city.lower() == selected_city.lower()),
            "",
        )
        open_24_7 = (request.args.get("open_24_7") or "").strip().lower() in (
            "1",
            "true",
            "yes",
            "on",
        )

        radius = request.args.get("radius", type=int)
        if radius not in (None, 5, 10, 20):
            radius = None
        sort = request.args.get("sort", "distance")
        if sort not in ("distance", "name"):
            sort = "distance"

        latitude = request.args.get("lat", type=float)
        longitude = request.args.get("lng", type=float)
        valid_latitude = latitude is not None and -90 <= latitude <= 90
        valid_longitude = longitude is not None and -180 <= longitude <= 180
        using_user_location = valid_latitude and valid_longitude
        if not valid_latitude:
            latitude = DEFAULT_LATITUDE
        if not valid_longitude:
            longitude = DEFAULT_LONGITUDE

        rows = self.facility_model.search_hospitals(
            q=keyword,
            city=selected_city,
            open24=open_24_7,
        )

        candidates = []
        for row in rows:
            row_latitude = row.get("lat", row.get("latitude"))
            row_longitude = row.get("lng", row.get("longitude"))
            try:
                distance_km = round(
                    self._distance_km(
                        latitude,
                        longitude,
                        float(row_latitude),
                        float(row_longitude),
                    ),
                    1,
                )
            except (TypeError, ValueError):
                distance_km = 0.0
            if radius is not None and distance_km > radius:
                continue
            candidates.append((row, distance_km))

        counts = {
            "all": len(candidates),
            "hospital": sum(1 for row, _ in candidates if self._is_hospital(row)),
            "emergency": sum(
                1 for row, _ in candidates if self._is_emergency(row)
            ),
            "trauma": sum(1 for row, _ in candidates if self._is_trauma(row)),
        }

        facilities = [
            self._facility_view(row, distance_km)
            for row, distance_km in candidates
            if self._matches_type(row, selected_type)
        ]
        if sort == "name":
            facilities.sort(key=lambda facility: facility["name"].lower())
        else:
            facilities.sort(
                key=lambda facility: (
                    facility["distance_km"],
                    facility["name"].lower(),
                )
            )
        for index, facility in enumerate(facilities, start=1):
            facility["num"] = index

        tab_args = (
            keyword,
            selected_city,
            open_24_7,
            radius,
            sort,
            using_user_location,
            latitude,
            longitude,
        )
        care_types = [
            {
                "key": key,
                "label": TYPE_PRESETS[key]["label"],
                "hint": TYPE_PRESETS[key]["hint"],
                "icon": TYPE_PRESETS[key]["icon"],
                "count": counts[key],
                "url": self._tab_url(key, *tab_args),
                "active": key == selected_type,
            }
            for key in FIND_CARE_TYPES
        ]
        reset_url = self._tab_url(selected_type, "", "", False, None, "distance", False, 0, 0)
        has_active_filters = bool(
            keyword
            or selected_city
            or open_24_7
            or radius
            or sort != "distance"
            or using_user_location
        )
        checked_at = datetime.now(NEPAL_TZ).strftime("%I:%M %p").lstrip("0")
        count = len(facilities)
        noun = preset["noun"]
        result_noun = noun if count == 1 else preset["noun_plural"]

        return render_template(
            "find_care.html",
            finder_type=selected_type,
            active_page=active_page,
            page_title=preset["page_title"],
            page_heading=preset["page_heading"],
            page_subtitle=preset["page_subtitle"],
            badge_label=preset["badge_label"],
            badge_icon=preset["badge_icon"],
            search_placeholder=preset["search_placeholder"],
            result_noun=result_noun,
            facilities=facilities,
            care_types=care_types,
            cities=CITIES,
            keyword=keyword,
            selected_city=selected_city,
            open_24_7=open_24_7,
            radius=radius,
            sort=sort,
            using_user_location=using_user_location,
            latitude=latitude,
            longitude=longitude,
            origin_label="your location" if using_user_location else "Kathmandu area",
            open_count=sum(1 for facility in facilities if facility["open_now"]),
            checked_at=checked_at,
            page_action=request.path,
            reset_url=reset_url,
            has_active_filters=has_active_filters,
        )
