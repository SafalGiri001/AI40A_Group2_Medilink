from werkzeug.security import check_password_hash, generate_password_hash

from app.models.base_model import BaseModel
from app.models.database import Database


class UserModel(BaseModel):
    """A single user of the app. Inherits find_by_id, find_all, etc."""

    @property
    def table(self):
        """Tell BaseModel which table to use (overrides the abstract one)."""
        return "users"

    def __init__(
        self,
        name=None,
        email=None,
        password=None,
        role="user",
        date_of_birth=None,
        phone=None,
        address=None,
        allergies=None,
        profile_photo=None,
        email_verified=True,
    ):
        self.name = name
        self.email = email
        self.__password = None
        self.role = role
        self.date_of_birth = date_of_birth
        self.phone = phone
        self.address = address
        self.allergies = allergies
        self.profile_photo = profile_photo
        self.email_verified = email_verified

        if password:
            self.set_password(password)

    def set_password(self, plain_password):
        """Hash and store the password. The only way to set it."""
        self.__password = generate_password_hash(plain_password)

    def check_password(self, plain_password):
        """Check if the given password matches the stored hash."""
        if self.__password is None:
            return False
        return check_password_hash(self.__password, plain_password)

    def set_mfa_enabled(self, user_id, enabled):
        """Turn optional email two-step verification on or off."""
        db = Database()
        try:
            db.execute(
                "UPDATE users SET mfa_enabled=%s WHERE id=%s",
                (1 if enabled else 0, user_id),
            )
        finally:
            db.close()

    def save(self):
        """Insert this user and the patient record linked to it."""
        db = Database()
        try:
            with db.transaction():
                user_id = db.execute(
                    "INSERT INTO users (name, email, password, role, email_verified) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (
                        self.name,
                        self.email,
                        self.__password,
                        self.role,
                        1 if self.email_verified else 0,
                    ),
                )
                db.execute(
                    "INSERT INTO patients (user_id, patient_code, full_name, email) "
                    "VALUES (%s, %s, %s, %s)",
                    (user_id, f"ML-{user_id:05d}", self.name, self.email),
                )
            return user_id
        finally:
            db.close()

    def delete_unverified_account(self, user_id):
        """Remove a signup that could not be verified (used when emailing fails)."""
        db = Database()
        try:
            with db.transaction():
                db.execute("DELETE FROM patients WHERE user_id = %s", (user_id,))
                db.execute(
                    "DELETE FROM users WHERE id = %s AND email_verified = 0",
                    (user_id,),
                )
        finally:
            db.close()

    def update(self, user_id, update_password=False):
        """Update a user. Only change the password if update_password=True."""
        db = Database()
        try:
            if update_password:
                db.execute(
                    "UPDATE users SET name=%s, email=%s, password=%s, role=%s WHERE id=%s",
                    (self.name, self.email, self.__password, self.role, user_id),
                )
            else:
                db.execute(
                    "UPDATE users SET name=%s, email=%s, role=%s WHERE id=%s",
                    (self.name, self.email, self.role, user_id),
                )
        finally:
            db.close()

    def update_profile(
        self, user_id, update_password=False, email_changed=False
    ):
        """Update profile details and keep the emergency health profile in sync."""
        db = Database()
        try:
            allergies = self.allergies or ""
            verified_clause = ", email_verified=0" if email_changed else ""
            with db.transaction():
                if update_password:
                    db.execute(
                        "UPDATE users "
                        "SET name=%s, email=%s, password=%s, date_of_birth=%s, "
                        "phone=%s, address=%s, allergies=%s"
                        + verified_clause
                        + " WHERE id=%s",
                        (
                            self.name,
                            self.email,
                            self.__password,
                            self.date_of_birth,
                            self.phone,
                            self.address,
                            allergies,
                            user_id,
                        ),
                    )
                else:
                    db.execute(
                        "UPDATE users "
                        "SET name=%s, email=%s, date_of_birth=%s, phone=%s, "
                        "address=%s, allergies=%s"
                        + verified_clause
                        + " WHERE id=%s",
                        (
                            self.name,
                            self.email,
                            self.date_of_birth,
                            self.phone,
                            self.address,
                            allergies,
                            user_id,
                        ),
                    )
                db.execute(
                    "INSERT INTO patient_health_profiles (user_id, allergies) "
                    "VALUES (%s, %s) ON DUPLICATE KEY UPDATE allergies = VALUES(allergies)",
                    (user_id, allergies),
                )
        finally:
            db.close()

    def replace_profile_photo(self, user_id, stored_name):
        """Set or clear the user's photo and return the previously stored name."""
        db = Database()
        try:
            row = db.fetch_one(
                "SELECT profile_photo FROM users WHERE id = %s", (user_id,)
            )
            previous = row.get("profile_photo") if row else None
            db.execute(
                "UPDATE users SET profile_photo = %s WHERE id = %s",
                (stored_name, user_id),
            )
            self.profile_photo = stored_name
            return previous
        finally:
            db.close()

    def change_password(self, user_id, plain_password):
        """Store a new hashed password for an existing user."""
        db = Database()
        try:
            db.execute(
                "UPDATE users SET password=%s WHERE id=%s",
                (generate_password_hash(plain_password), user_id),
            )
        finally:
            db.close()

    def update_password(self, user_id, plain_password):
        """Alias kept for the password reset flow."""
        return self.change_password(user_id, plain_password)

    def update_account(self, user_id, name, email):
        """Update account name and email (used by the admin profile page)."""
        db = Database()
        try:
            db.execute(
                "UPDATE users SET name=%s, email=%s WHERE id=%s",
                (name, email, user_id),
            )
        finally:
            db.close()

    def email_exists(self, exclude_id=None):
        """Check if this email is already used. exclude_id skips one user."""
        db = Database()
        try:
            if exclude_id:
                result = db.fetch_one(
                    "SELECT id FROM users WHERE email = %s AND id != %s",
                    (self.email, exclude_id),
                )
            else:
                result = db.fetch_one(
                    "SELECT id FROM users WHERE email = %s", (self.email,)
                )
            return result is not None
        finally:
            db.close()

    def find_emergency_profile(self, user_id):
        """Load the emergency details shared with the medical vault."""
        db = Database()
        try:
            return db.fetch_one(
                """
                SELECT
                    u.id,
                    u.name,
                    u.phone,
                    u.emergency_qr_version,
                    h.blood_group,
                    u.allergies AS allergies,
                    h.medical_conditions,
                    h.medications,
                    h.emergency_contact_name,
                    h.emergency_contact_phone,
                    h.updated_at AS emergency_updated_at
                FROM users u
                LEFT JOIN patient_health_profiles h ON h.user_id = u.id
                WHERE u.id = %s
                """,
                (user_id,),
            )
        finally:
            db.close()

    def update_emergency_info(self, user_id, info):
        """Save the emergency details shown on the QR card and in the vault."""
        allergies = info.get("allergies") or ""
        db = Database()
        try:
            with db.transaction():
                db.execute(
                    """
                    INSERT INTO patient_health_profiles (
                        user_id,
                        blood_group,
                        allergies,
                        medical_conditions,
                        medications,
                        emergency_contact_name,
                        emergency_contact_phone,
                        updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
                    ON DUPLICATE KEY UPDATE
                        blood_group=VALUES(blood_group),
                        allergies=VALUES(allergies),
                        medical_conditions=VALUES(medical_conditions),
                        medications=VALUES(medications),
                        emergency_contact_name=VALUES(emergency_contact_name),
                        emergency_contact_phone=VALUES(emergency_contact_phone),
                        updated_at=NOW()
                    """,
                    (
                        user_id,
                        info.get("blood_group") or "",
                        allergies,
                        info.get("medical_conditions") or "",
                        info.get("medications") or "",
                        info.get("emergency_contact_name") or "",
                        info.get("emergency_contact_phone") or "",
                    ),
                )
                db.execute(
                    "UPDATE users SET allergies=%s WHERE id=%s",
                    (allergies, user_id),
                )
        finally:
            db.close()

    def rotate_emergency_token(self, user_id):
        """Invalidate previously issued emergency QR tokens for this user."""
        db = Database()
        try:
            db.execute(
                "UPDATE users SET emergency_qr_version = "
                "emergency_qr_version + 1 WHERE id=%s",
                (user_id,),
            )
        finally:
            db.close()

    @classmethod
    def from_db(cls, data):
        """Build a user object from a database row (dictionary)."""
        if data is None:
            return None
        user = cls()
        user.name = data["name"]
        user.email = data["email"]
        user.__password = data["password"]
        user.role = data["role"]
        user.date_of_birth = data.get("date_of_birth")
        user.phone = data.get("phone")
        user.address = data.get("address")
        user.allergies = data.get("allergies") or ""
        user.profile_photo = data.get("profile_photo") or None
        return user

    def __str__(self):
        """What print(user) shows."""
        return f"UserModel(name={self.name}, email={self.email}, role={self.role})"

    def __repr__(self):
        """Developer-friendly text for debugging."""
        return f"<UserModel email={self.email}>"
