from flask import render_template

from app.controllers.base_controller import BaseController

SAMPLE_REMINDERS = [
    {
        "id": "sample-metformin-morning",
        "medicine": "Metformin",
        "dose": "500 mg",
        "time": "08:00",
        "instruction": "After breakfast",
        "status": "pending",
    },
    {
        "id": "sample-amlodipine-morning",
        "medicine": "Amlodipine",
        "dose": "5 mg",
        "time": "09:00",
        "instruction": "After breakfast",
        "status": "pending",
    },
    {
        "id": "sample-metformin-afternoon",
        "medicine": "Metformin",
        "dose": "500 mg",
        "time": "13:30",
        "instruction": "After lunch",
        "status": "pending",
    },
    {
        "id": "sample-atorvastatin-night",
        "medicine": "Atorvastatin",
        "dose": "10 mg",
        "time": "21:00",
        "instruction": "Before bed",
        "status": "pending",
    },
]


class MedicineReminderController(BaseController):
    def index(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to use the medicine reminder demo.",
                "error",
                "auth.login",
            )

        return render_template(
            "medicine-reminder.html",
            sample_reminders=SAMPLE_REMINDERS,
        )
