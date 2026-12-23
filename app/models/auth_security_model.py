"""Database access for password reset links and two-step verification codes."""

import hashlib
from datetime import datetime, timezone

from app.models.base_model import BaseModel
from app.models.database import Database


def hash_secret(value):
    """Store only a SHA-256 digest; raw reset links and codes never hit the DB."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AuthSecurityModel(BaseModel):
    @property
    def table(self):
        return "password_reset_tokens"

    def create_password_reset_token(
        self, user_id, token_hash, expires_at, now=None
    ):
        now = now or utc_now()
        db = Database()
        try:
            with db.transaction():
                db.execute(
                    "UPDATE password_reset_tokens SET used_at=%s "
                    "WHERE user_id=%s AND used_at IS NULL",
                    (now, user_id),
                )
                return db.execute(
                    "INSERT INTO password_reset_tokens "
                    "(user_id, token_hash, expires_at, created_at) "
                    "VALUES (%s, %s, %s, %s)",
                    (user_id, token_hash, expires_at, now),
                )
        finally:
            db.close()

    def find_valid_password_reset_token(self, token_hash, now=None):
        now = now or utc_now()
        db = Database()
        try:
            return db.fetch_one(
                "SELECT * FROM password_reset_tokens "
                "WHERE token_hash=%s AND used_at IS NULL AND expires_at > %s "
                "ORDER BY id DESC LIMIT 1",
                (token_hash, now),
            )
        finally:
            db.close()

    def consume_password_reset_token(self, token_id, now=None):
        now = now or utc_now()
        db = Database()
        try:
            db.execute(
                "UPDATE password_reset_tokens SET used_at=%s "
                "WHERE id=%s AND used_at IS NULL",
                (now, token_id),
            )
        finally:
            db.close()

    def invalidate_password_reset_tokens(self, user_id, now=None):
        now = now or utc_now()
        db = Database()
        try:
            db.execute(
                "UPDATE password_reset_tokens SET used_at=%s "
                "WHERE user_id=%s AND used_at IS NULL",
                (now, user_id),
            )
        finally:
            db.close()
