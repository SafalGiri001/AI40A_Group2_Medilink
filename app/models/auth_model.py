from pymysql.err import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from app.models.database import Database


class AuthModel:
    @staticmethod
    def authenticate(email, password):
        db = Database()
        try:
            user = db.fetch_one(
                """
                SELECT id, name, email, password
                FROM users
                WHERE email = %s
                """,
                (email,),
            )
        finally:
            db.close()

        if user and check_password_hash(user["password"], password):
            return {
                "id": user["id"],
                "name": user["name"],
                "email": user["email"],
            }
        return None

    @staticmethod
    def create_user(name, email, password):
        db = Database()
        try:
            db.execute(
                """
                INSERT INTO users (name, email, password)
                VALUES (%s, %s, %s)
                """,
                (name, email, generate_password_hash(password)),
            )
        except IntegrityError as error:
            raise ValueError("An account with this email already exists.") from error
        finally:
            db.close()
