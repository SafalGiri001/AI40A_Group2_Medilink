from datetime import date, datetime

from pymysql.err import IntegrityError

from app.models.base_model import BaseModel
from app.models.database import Database


def _iso_datetime(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat(sep=" ", timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _display_date(value):
    if value is None:
        return ""
    if isinstance(value, (datetime, date)):
        return value.strftime("%d %b %Y")
    text = str(value)
    try:
        return datetime.fromisoformat(text).strftime("%d %b %Y")
    except ValueError:
        try:
            return date.fromisoformat(text[:10]).strftime("%d %b %Y")
        except ValueError:
            return text


def _serialize_review(row, current_user_id=None):
    created_at = row.get("created_at")
    updated_at = row.get("updated_at")
    owner_id = row.get("user_id")
    is_own = (
        current_user_id is not None
        and owner_id is not None
        and int(owner_id) == int(current_user_id)
    )
    return {
        "id": row.get("id"),
        "patient_name": row.get("patient_name") or "Patient",
        "rating": int(row.get("rating") or 0),
        "comment": row.get("comment") or "",
        "created_at": _iso_datetime(created_at),
        "updated_at": _iso_datetime(updated_at),
        "display_date": _display_date(created_at),
        "edited": updated_at is not None,
        "is_own": is_own,
    }


class DoctorModel(BaseModel):
    """Doctors, their profile content, and appointment booking."""

    @property
    def table(self):
        """Tell BaseModel which table to use (overrides the abstract one)."""
        return "doctors"

    def search(self, keyword="", specialty=""):
        """Find doctors by name/specialty/hospital, joined with hospital info."""
        keyword = keyword.strip()
        specialty = specialty.strip()

        clauses = []
        params = []

        if keyword:
            clauses.append(
                "(d.full_name LIKE %s OR d.short_name LIKE %s OR d.specialty LIKE %s OR h.name LIKE %s)"
            )
            params.extend([f"%{keyword}%"] * 4)

        if specialty:
            clauses.append("d.specialty LIKE %s")
            params.append(f"%{specialty}%")

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        db = Database()
        try:
            rows = db.fetch_all(
                f"""
                SELECT d.id, d.full_name, d.short_name, d.specialty, d.qualification,
                       d.rating, d.review_count, d.experience_years, d.experience_label,
                       d.opd_fee_usd, d.opd_fee_npr, d.image_url, d.available,
                       h.id AS hospital_id, h.name AS hospital_name,
                       COALESCE((
                           SELECT COUNT(*) FROM doctor_slots s
                           WHERE s.doctor_id = d.id AND s.slot_date = CURDATE()
                             AND s.slot_status = 'available'
                       ), 0) AS slots_today,
                       (
                           SELECT MIN(s.slot_date) FROM doctor_slots s
                           WHERE s.doctor_id = d.id AND s.slot_date >= CURDATE()
                             AND s.slot_status = 'available'
                       ) AS next_slot_date
                FROM doctors d
                JOIN hospitals h ON h.id = d.hospital_id
                {where}
                ORDER BY d.id
                """,
                tuple(params),
            )
        finally:
            db.close()

        for row in rows:
            row["rating"] = float(row["rating"])
            row["slots_today"] = int(row.get("slots_today") or 0)
            row["next_slot_date"] = (
                str(row["next_slot_date"])[:10]
                if row.get("next_slot_date")
                else None
            )
        return rows

    def specialties(self):
        """Every specialty on offer, for the filter dropdown."""
        db = Database()
        try:
            rows = db.fetch_all(
                "SELECT DISTINCT specialty FROM doctors ORDER BY specialty"
            )
        finally:
            db.close()
        return [row["specialty"] for row in rows]

    def list_summaries(self):
        """All doctors, used for the profile page's client-side data."""
        return self.search()

    def get_profile(self, doctor_id, user_id=None):
        """Assemble one doctor's full profile for the profile page/API."""
        db = Database()
        try:
            doctor = db.fetch_one(
                """
                SELECT d.*, h.id AS hospital_id, h.name AS hospital_name,
                       h.address AS hospital_address,
                       h.city AS hospital_city, h.phone AS hospital_phone
                FROM doctors d
                JOIN hospitals h ON h.id = d.hospital_id
                WHERE d.id = %s
                """,
                (doctor_id,),
            )
            if not doctor:
                return None

            specialties = [
                row["tag_name"]
                for row in db.fetch_all(
                    "SELECT tag_name FROM doctor_specialties WHERE doctor_id = %s ORDER BY id",
                    (doctor_id,),
                )
            ]
            education = db.fetch_all(
                "SELECT icon_name, credential_text FROM doctor_education "
                "WHERE doctor_id = %s ORDER BY id",
                (doctor_id,),
            )
            insurances = [
                row["insurance_name"]
                for row in db.fetch_all(
                    "SELECT insurance_name FROM doctor_insurances "
                    "WHERE doctor_id = %s ORDER BY id",
                    (doctor_id,),
                )
            ]
            raw_reviews = db.fetch_all(
                "SELECT id, user_id, patient_name, rating, comment, "
                "created_at, updated_at FROM doctor_reviews "
                "WHERE doctor_id = %s ORDER BY created_at DESC, id DESC",
                (doctor_id,),
            )
            slots = db.fetch_all(
                "SELECT id, slot_date, slot_month, slot_day, slot_month_short, "
                "slot_time, slot_status, consultation_type FROM doctor_slots "
                "WHERE doctor_id = %s AND slot_date >= %s",
                (doctor_id, date.today().isoformat()),
            )
        finally:
            db.close()

        doctor["rating"] = float(doctor["rating"])
        reviews = [_serialize_review(row, user_id) for row in raw_reviews]
        # Keep the signed-in user's own review visible at the top of the summary.
        reviews.sort(key=lambda item: not item["is_own"])
        if reviews:
            doctor["review_count"] = len(reviews)
            doctor["rating"] = round(
                sum(float(review["rating"]) for review in reviews) / len(reviews), 1
            )

        dates = {}
        for slot in slots:
            day = dates.setdefault(
                slot["slot_date"],
                {
                    "slot_date": slot["slot_date"],
                    "slot_month": slot["slot_month"],
                    "slot_day": slot["slot_day"],
                    "slot_month_short": slot["slot_month_short"],
                    "slots": [],
                },
            )
            status = slot.get("slot_status") or "available"
            if status not in ("available", "booked", "unavailable"):
                status = "available"
            day["slots"].append(
                {
                    "id": slot["id"],
                    "slot_time": slot["slot_time"],
                    "status": status,
                    "consultation_type": slot.get("consultation_type")
                    or "In-person OPD",
                }
            )

        for day in dates.values():
            day["slots"].sort(
                key=lambda s: datetime.strptime(s["slot_time"], "%I:%M %p")
            )

        return {
            "doctor": doctor,
            "specialties": specialties,
            "education": education,
            "insurances": insurances,
            "reviews": reviews,
            "dates": sorted(dates.values(), key=lambda d: d["slot_date"]),
        }

    def get_patient(self, user_id):
        """Find the patient record linked to a logged-in user."""
        db = Database()
        try:
            return db.fetch_one(
                "SELECT id, full_name, patient_code FROM patients WHERE user_id = %s",
                (user_id,),
            )
        finally:
            db.close()

    def book_appointment(self, patient_id, doctor_id, slot_id, consultation_type):
        """Reserve a demo slot. Returns (appointment, error)."""
        db = Database()
        try:
            slot = db.fetch_one(
                """
                SELECT s.id, s.slot_date, s.slot_time, s.slot_status,
                       s.consultation_type,
                       d.full_name AS doctor_name, d.opd_fee_usd, d.opd_fee_npr,
                       d.available AS doctor_available
                FROM doctor_slots s
                JOIN doctors d ON d.id = s.doctor_id
                WHERE s.id = %s AND s.doctor_id = %s
                """,
                (slot_id, doctor_id),
            )
            if not slot:
                return None, "That time slot is not available for this doctor."

            status = slot.get("slot_status") or "available"
            if status == "booked":
                return None, "This time slot has already been booked."
            if status == "unavailable":
                return None, "This time slot is unavailable."
            if slot["slot_date"] < date.today().isoformat():
                return None, "That time slot is in the past."
            if not slot.get("doctor_available"):
                return None, "This doctor is not currently accepting demo reservations."

            consultation_type = (
                str(
                    slot.get("consultation_type")
                    or consultation_type
                    or "In-person OPD"
                ).strip()[:60]
                or "In-person OPD"
            )
            fee_label = f"${slot['opd_fee_usd']} / Rs. {slot['opd_fee_npr']:,}"

            with db.transaction():
                db.execute(
                    "UPDATE doctor_slots SET slot_status = 'booked' "
                    "WHERE id = %s AND doctor_id = %s AND slot_status = 'available'",
                    (slot_id, doctor_id),
                )
                claimed = db.fetch_one("SELECT ROW_COUNT() AS affected")["affected"]
                if claimed != 1:
                    return None, "This time slot is no longer available."

                appointment_id = db.execute(
                    """
                    INSERT INTO appointments
                        (patient_id, doctor_id, slot_id, appointment_date,
                         appointment_time, consultation_type, fee_label, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 'Demo Reserved')
                    """,
                    (
                        patient_id,
                        doctor_id,
                        slot_id,
                        slot["slot_date"],
                        slot["slot_time"],
                        consultation_type,
                        fee_label,
                    ),
                )

            return {
                "id": appointment_id,
                "doctor_name": slot["doctor_name"],
                "date": slot["slot_date"],
                "time": slot["slot_time"],
                "consultation_type": consultation_type,
                "fee_label": fee_label,
                "status": "Demo Reserved",
            }, None
        finally:
            db.close()

    def appointments_for(self, user_id):
        """All appointments belonging to the patient linked to this user."""
        db = Database()
        try:
            rows = db.fetch_all(
                """
                SELECT a.id, a.appointment_date, a.appointment_time,
                       a.consultation_type, a.fee_label, a.status,
                       d.full_name AS doctor_name, d.specialty,
                       h.name AS hospital_name
                FROM appointments a
                JOIN patients p ON p.id = a.patient_id
                JOIN doctors d ON d.id = a.doctor_id
                JOIN hospitals h ON h.id = d.hospital_id
                WHERE p.user_id = %s
                ORDER BY a.created_at DESC, a.id DESC
                """,
                (user_id,),
            )
        finally:
            db.close()
        return rows

    @staticmethod
    def _refresh_doctor_summary(db, doctor_id):
        summary = db.fetch_one(
            "SELECT COUNT(*) AS total, COALESCE(AVG(rating), 0) AS average "
            "FROM doctor_reviews WHERE doctor_id = %s",
            (doctor_id,),
        )
        average = round(float(summary["average"]), 1)
        total = int(summary["total"])
        db.execute(
            "UPDATE doctors SET review_count = %s, rating = %s WHERE id = %s",
            (total, average, doctor_id),
        )
        return average, total

    @staticmethod
    def _fetch_review(db, review_id, current_user_id=None):
        row = db.fetch_one(
            "SELECT id, user_id, patient_name, rating, comment, "
            "created_at, updated_at FROM doctor_reviews WHERE id = %s",
            (review_id,),
        )
        return _serialize_review(row, current_user_id) if row else None

    def add_review(self, doctor_id, user_id, patient_name, rating, comment):
        """Store one review per user and refresh the doctor's rating summary."""
        db = Database()
        try:
            doctor = db.fetch_one("SELECT id FROM doctors WHERE id = %s", (doctor_id,))
            if not doctor:
                return None, "doctor_not_found"

            existing = db.fetch_one(
                "SELECT id FROM doctor_reviews WHERE doctor_id = %s AND user_id = %s",
                (doctor_id, user_id),
            )
            if existing:
                return None, "duplicate_review"

            try:
                with db.transaction():
                    review_id = db.execute(
                        "INSERT INTO doctor_reviews "
                        "(doctor_id, user_id, patient_name, rating, comment) "
                        "VALUES (%s, %s, %s, %s, %s)",
                        (doctor_id, user_id, patient_name, rating, comment),
                    )
                    average, total = self._refresh_doctor_summary(db, doctor_id)
            except IntegrityError:
                return None, "duplicate_review"

            review = self._fetch_review(db, review_id, user_id)
            if review:
                review["rating_average"] = average
                review["review_count"] = total
            return review, None
        finally:
            db.close()

    def update_review(self, doctor_id, review_id, user_id, rating, comment):
        """Update a review only when it belongs to the signed-in user."""
        db = Database()
        try:
            row = db.fetch_one(
                "SELECT id, user_id FROM doctor_reviews "
                "WHERE id = %s AND doctor_id = %s",
                (review_id, doctor_id),
            )
            if not row:
                return None, "review_not_found"
            if row.get("user_id") is None or int(row["user_id"]) != int(user_id):
                return None, "not_owner"

            with db.transaction():
                db.execute(
                    "UPDATE doctor_reviews SET rating = %s, comment = %s, "
                    "updated_at = CURRENT_TIMESTAMP "
                    "WHERE id = %s AND doctor_id = %s AND user_id = %s",
                    (rating, comment, review_id, doctor_id, user_id),
                )
                average, total = self._refresh_doctor_summary(db, doctor_id)

            review = self._fetch_review(db, review_id, user_id)
            if review:
                review["rating_average"] = average
                review["review_count"] = total
            return review, None
        finally:
            db.close()

    def delete_review(self, doctor_id, review_id, user_id):
        """Delete a review only when it belongs to the signed-in user."""
        db = Database()
        try:
            row = db.fetch_one(
                "SELECT id, user_id FROM doctor_reviews "
                "WHERE id = %s AND doctor_id = %s",
                (review_id, doctor_id),
            )
            if not row:
                return None, "review_not_found"
            if row.get("user_id") is None or int(row["user_id"]) != int(user_id):
                return None, "not_owner"

            with db.transaction():
                db.execute(
                    "DELETE FROM doctor_reviews "
                    "WHERE id = %s AND doctor_id = %s AND user_id = %s",
                    (review_id, doctor_id, user_id),
                )
                average, total = self._refresh_doctor_summary(db, doctor_id)

            return {
                "deleted_id": review_id,
                "rating_average": average,
                "review_count": total,
            }, None
        finally:
            db.close()
