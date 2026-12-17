from flask import render_template, request

from app.controllers.base_controller import BaseController
from app.models.hospitalsearch_model import HospitalSearchModel


class HospitalSearchController(BaseController):
    def __init__(self):
        pass

    def search(self):
        keyword = (request.args.get("keyword") or request.args.get("q") or "").strip()
        city = request.args.get("city", "").strip()
        category = request.args.get("category", "").strip().lower()
        open_24_7 = request.args.get("open_24_7") in {"1", "true", "on"}

        # Always embed the full directory so the client-side filters can switch
        # between "All Facility Types" and each category without losing rows.
        hospitals = HospitalSearchModel.search()

        return render_template(
            "hospitalsearch.html",
            hospitals=hospitals,
            cities=HospitalSearchModel.cities(),
            keyword=keyword,
            selected_city=city,
            selected_category=category,
            open_24_7=open_24_7,
        )