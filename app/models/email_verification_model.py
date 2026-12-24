import hashlib
import hmac
import secrets

import config
from app.models.base_model import BaseModel
from app.models.database import Database


class EmailVerificationModel(BaseModel):
    """Stores hashed 6-digit signup codes and marks accounts as verified."""

    CODE_LENGTH = 6
    purpose = "signup"

    @property
    def table(self):
        return "email_verification_codes"

    @staticmethod
    def generate_code():
        return f"{secrets.randbelow(10 ** EmailVerificationModel.CODE_LENGTH):0{EmailVerificationModel.CODE_LENGTH}d}"

    @staticmethod
    def hash_code(code):
        return hmac.new(
            str(config.SECRET_KEY).encode("utf-8"),
            str(code).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def issue_code(self, user_id):
        """Replace any earlier code for this user and return the new plain code."""
        code = self.generate_code()
        db = Database()
        try:
            with db.transaction():
                db.execute(
                    "DELETE FROM email_verification_codes "
                    "WHERE user_id = %s AND purpose = %s",
                    (user_id, self.purpose),
                )
                db.execute(
                    "INSERT INTO email_verification_codes "
                    "(user_id, code_hash, expires_at, purpose) "
                    "VALUES (%s, %s, DATE_ADD(NOW(), INTERVAL %s MINUTE), %s)",
                    (
                        user_id,
                        self.hash_code(code),
                        config.VERIFICATION_CODE_TTL_MINUTES,
                        self.purpose,
                    ),
                )
            return code
        finally:
            db.close()

    def verify(self, user_id, submitted_code):
        """Check a submitted code.

        Returns "ok" when the account is verified, otherwise one of
        "missing", "locked", "expired" or "invalid".
        """
        db = Database()
        try:
            row = db.fetch_one(
                "SELECT id, code_hash, attempts, (expires_at < NOW()) AS is_expired "
                "FROM email_verification_codes WHERE user_id = %s AND purpose = %s "
                "ORDER BY id DESC LIMIT 1",
                (user_id, self.purpose),
            )
            if row is None:
                return "missing"
            if int(row["attempts"]) >= config.VERIFICATION_MAX_ATTEMPTS:
                return "locked"
            if row["is_expired"]:
                return "expired"
            if not hmac.compare_digest(
                row["code_hash"], self.hash_code(submitted_code.strip())
            ):
                attempts = int(row["attempts"]) + 1
                db.execute(
                    "UPDATE email_verification_codes SET attempts = %s WHERE id = %s",
                    (attempts, row["id"]),
                )
                return "locked" if attempts >= config.VERIFICATION_MAX_ATTEMPTS else "invalid"

            with db.transaction():
                db.execute(
                    "UPDATE users SET email_verified = 1 WHERE id = %s", (user_id,)
                )
                db.execute(
                    "DELETE FROM email_verification_codes "
                    "WHERE user_id = %s AND purpose = %s",
                    (user_id, self.purpose),
                )
            return "ok"
        finally:
            db.close()

    def delete_for_user(self, user_id):
        db = Database()
        try:
            db.execute(
                "DELETE FROM email_verification_codes WHERE user_id = %s", (user_id,)
            )
        finally:
            db.close()


class PasswordResetModel(EmailVerificationModel):
    """Hashed codes for resetting a forgotten password (same table, own purpose)."""

    purpose = "password_reset"
