from flask import render_template


class EmergencyController:
    def __init__(self):
        pass

    def emergency_contact(self):
        return render_template("emergency-contact.html")

    def emergency_finder(self):
        return render_template("emergencyfinder.html")
