from app.models.base_model import BaseModel
from app.models.database import Database


class UserModel(BaseModel):
    @property
    def table(self):
        return "users"

    def create(self, name, email, password, role="user"):
        """Insert a new user and return the created record."""
        db = Database()
        try:
            db.execute(
                """
                INSERT INTO users (name, email, password, role)
                VALUES (%s, %s, %s, %s)
                """,
                (name, email, password, role),
            )
            return self.find_by("email", email)
        finally:
            db.close()