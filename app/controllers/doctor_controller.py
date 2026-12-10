from flask import render_template, request

from app.controllers.base_controller import BaseController
from app.models.doctor_model import DoctorModel


class DoctorController(BaseController):
    def __init__(self):
        self.doctor_model = DoctorModel()

    def search(self):
        keyword = request.args.get("q", "").strip()
        specialty = request.args.get("specialty", "").strip()

        return render_template(
            "doctor-search.html",
            doctors=self.doctor_model.search(keyword, specialty),
            specialties=self.doctor_model.specialties(),
            keyword=keyword,
            selected_specialty=specialty,
        )
