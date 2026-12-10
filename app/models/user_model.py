from werkzeug.security import check_password_hash, generate_password_hash

from app.models.base_model import BaseModel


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
