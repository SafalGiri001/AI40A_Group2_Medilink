from flask import jsonify, render_template

from app.models.emergency_contact_model import EmergencyContactModel


class EmergencyController:
    def __init__(self):
        pass

    def emergency_contact(self):
        return render_template("emergency-contact.html")

    def emergency_support(self):
        return render_template("emergency-support.html")

    def api_contacts(self):
        return jsonify(EmergencyContactModel.grouped())

    def emergency_finder(self):
        return render_template("emergencyfinder.html")
