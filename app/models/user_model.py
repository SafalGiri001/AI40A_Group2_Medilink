from werkzeug.security import check_password_hash, generate_password_hash

from app.models.base_model import BaseModel
from app.models.database import Database


class UserModel(BaseModel):
    """A single user of the app. Inherits find_by_id, find_all, etc."""

    @property
    def table(self):
        """Tell BaseModel which table to use (overrides the abstract one)."""
        return "users"

    def __init__(self, name=None, email=None, password=None, role="user"):
        self.name = name
        self.email = email
        self.__password = None
        self.role = role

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

    def save(self):
        """Insert this user into the database."""
        db = Database()
        db.execute(
            "INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, %s)",
            (self.name, self.email, self.__password, self.role),
        )
        db.close()

    def update(self, user_id, update_password=False):
        """Update a user. Only change the password if update_password=True."""
        db = Database()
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
        db.close()

    def update_profile(self, user_id, update_password=False):
        """Update name, email and optionally password (no role change)."""
        db = Database()
        if update_password:
            db.execute(
                "UPDATE users SET name=%s, email=%s, password=%s WHERE id=%s",
                (self.name, self.email, self.__password, user_id),
            )
        else:
            db.execute(
                "UPDATE users SET name=%s, email=%s WHERE id=%s",
                (self.name, self.email, user_id),
            )
        db.close()
