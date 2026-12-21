import json

from pymysql.err import IntegrityError

from app.models.database import Database
from app.models.doctor_model import _serialize_review


class HospitalModel:
    @staticmethod
    def get_by_id(hospital_id):
        return HospitalModel._fetch(
            "WHERE id = %s",
            (hospital_id,),
        )

    @staticmethod
    def get_default():
        return HospitalModel._fetch(
            "ORDER BY id ASC LIMIT 1",
            (),
        )

    @staticmethod
    def _fetch(where_clause, params):
        db = Database()
        try:
            hospital = db.fetch_one(
                f"""
                SELECT id, name, facility_type, address, city, latitude,
                       longitude, overview, phone, emergency_phone,
                       hours_badge, opd_hours, er_hours, departments AS departments_json,
                       facilities AS facilities_json
                FROM hospitals
                {where_clause}
                """,
                params,
            )
        finally:
            db.close()

        if hospital:
            hospital["departments"] = HospitalModel._decode_json(
                hospital["departments_json"]
            )
            hospital["facilities"] = HospitalModel._decode_json(
                hospital["facilities_json"]
            )
        return hospital

    @staticmethod
    def _decode_json(value):
        if isinstance(value, str):
            return json.loads(value)
        return value or []

    @staticmethod
    def get_reviews(hospital_id, user_id=None):
        """Return hospital reviews with the signed-in user's own review first."""
        db = Database()
        try:
            rows = db.fetch_all(
                "SELECT id, user_id, patient_name, rating, comment, "
                "created_at, updated_at FROM hospital_reviews "
                "WHERE hospital_id = %s ORDER BY created_at DESC, id DESC",
                (hospital_id,),
            )
        finally:
            db.close()

        reviews = [_serialize_review(row, user_id) for row in rows]
        reviews.sort(key=lambda item: not item["is_own"])
        return reviews

    @staticmethod
    def get_patient_name(user_id):
        db = Database()
        try:
            patient = db.fetch_one(
                "SELECT full_name FROM patients WHERE user_id = %s",
                (user_id,),
            )
        finally:
            db.close()
        return patient["full_name"] if patient else None

    @staticmethod
    def _review_summary(db, hospital_id):
        summary = db.fetch_one(
            "SELECT COUNT(*) AS total, COALESCE(AVG(rating), 0) AS average "
            "FROM hospital_reviews WHERE hospital_id = %s",
            (hospital_id,),
        )
        return round(float(summary["average"]), 1), int(summary["total"])

    @staticmethod
    def _fetch_review(db, review_id, current_user_id=None):
        row = db.fetch_one(
            "SELECT id, user_id, patient_name, rating, comment, "
            "created_at, updated_at FROM hospital_reviews WHERE id = %s",
            (review_id,),
        )
        return _serialize_review(row, current_user_id) if row else None

    @staticmethod
    def add_review(hospital_id, user_id, patient_name, rating, comment):
        """Store one review per user for a hospital."""
        db = Database()
        try:
            hospital = db.fetch_one(
                "SELECT id FROM hospitals WHERE id = %s", (hospital_id,)
            )
            if not hospital:
                return None, "hospital_not_found"

            existing = db.fetch_one(
                "SELECT id FROM hospital_reviews WHERE hospital_id = %s AND user_id = %s",
                (hospital_id, user_id),
            )
            if existing:
                return None, "duplicate_review"

            try:
                with db.transaction():
                    review_id = db.execute(
                        "INSERT INTO hospital_reviews "
                        "(hospital_id, user_id, patient_name, rating, comment) "
                        "VALUES (%s, %s, %s, %s, %s)",
                        (hospital_id, user_id, patient_name, rating, comment),
                    )
                    average, total = HospitalModel._review_summary(db, hospital_id)
            except IntegrityError:
                return None, "duplicate_review"

            review = HospitalModel._fetch_review(db, review_id, user_id)
            if review:
                review["rating_average"] = average
                review["review_count"] = total
            return review, None
        finally:
            db.close()

    @staticmethod
    def update_review(hospital_id, review_id, user_id, rating, comment):
        """Update a review only when it belongs to the signed-in user."""
        db = Database()
        try:
            row = db.fetch_one(
                "SELECT id, user_id FROM hospital_reviews "
                "WHERE id = %s AND hospital_id = %s",
                (review_id, hospital_id),
            )
            if not row:
                return None, "review_not_found"
            if row.get("user_id") is None or int(row["user_id"]) != int(user_id):
                return None, "not_owner"

            with db.transaction():
                db.execute(
                    "UPDATE hospital_reviews SET rating = %s, comment = %s, "
                    "updated_at = CURRENT_TIMESTAMP "
                    "WHERE id = %s AND hospital_id = %s AND user_id = %s",
                    (rating, comment, review_id, hospital_id, user_id),
                )
                average, total = HospitalModel._review_summary(db, hospital_id)

            review = HospitalModel._fetch_review(db, review_id, user_id)
            if review:
                review["rating_average"] = average
                review["review_count"] = total
            return review, None
        finally:
            db.close()

    @staticmethod
    def delete_review(hospital_id, review_id, user_id):
        """Delete a review only when it belongs to the signed-in user."""
        db = Database()
        try:
            row = db.fetch_one(
                "SELECT id, user_id FROM hospital_reviews "
                "WHERE id = %s AND hospital_id = %s",
                (review_id, hospital_id),
            )
            if not row:
                return None, "review_not_found"
            if row.get("user_id") is None or int(row["user_id"]) != int(user_id):
                return None, "not_owner"

            with db.transaction():
                db.execute(
                    "DELETE FROM hospital_reviews "
                    "WHERE id = %s AND hospital_id = %s AND user_id = %s",
                    (review_id, hospital_id, user_id),
                )
                average, total = HospitalModel._review_summary(db, hospital_id)

            return {
                "deleted_id": review_id,
                "rating_average": average,
                "review_count": total,
            }, None
        finally:
            db.close()
