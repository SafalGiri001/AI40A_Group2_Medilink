from flask import render_template


class EmergencyController:

    def emergency_contact(self):
        return render_template("emergency-contact.html")
