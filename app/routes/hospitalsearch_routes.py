from flask import Blueprint

from app.controllers.hospitalsearch_controller import HospitalSearchController


class HospitalSearchRoutes:
    def __init__(self):
        self.bp = Blueprint("hospitalsearch", __name__)
        self.controller = HospitalSearchController()

    def register(self):
        self.bp.add_url_rule(
            "/hospitalsearch",
            endpoint="hospitalsearch",
            view_func=self.controller.search,
            methods=["GET"],
        )