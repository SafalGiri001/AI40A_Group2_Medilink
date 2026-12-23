from flask import abort, render_template

from app.controllers.base_controller import BaseController
from app.models.database import Database


class PagesController(BaseController):
    def home(self):
        return render_template("homepage.html")

    def about(self):
        return render_template("about.html")

    def contact(self):
        return render_template("contact.html")

    def privacy(self):
        return render_template("privacy-policy.html")

    def terms(self):
        return render_template("terms-of-use.html")

    def first_aid(self):
        return render_template("first_aid.html")

    def first_aid_guide(self, topic):

        db = Database()

        try:
            # Retrieve guide information
            guide = db.fetch_one(
                """
                SELECT *
                FROM first_aid_guides
                WHERE slug = %s
                """,
                (topic,)
            )

            # Check whether guide exists
            if not guide:
                abort(404)

            # Retrieve all instructions
            items = db.fetch_all(
                """
                SELECT item_type, item_order, content
                FROM first_aid_guide_items
                WHERE guide_id = %s
                ORDER BY item_type, item_order
                """,
                (guide["guide_id"],)
            )

            # Separate steps and things to avoid
            guide["steps"] = []
            guide["avoid"] = []

            for item in items:

                if item["item_type"] == "step":
                    guide["steps"].append(item["content"])

                elif item["item_type"] == "avoid":
                    guide["avoid"].append(item["content"])

            # Display guide page
            return render_template(
                "first_aid_guides/guide_detail.html",
                guide=guide
            )

        finally:
            db.close()