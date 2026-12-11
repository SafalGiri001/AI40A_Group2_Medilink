from app.models.database import Database


class ProfileModel:
    @staticmethod
    def get_by_id(user_id):
        db = Database()
        try:
            profile = db.fetch_one(
                """
                SELECT id, name, email, date_of_birth, phone, address
                FROM users
                WHERE id = %s
                """,
                (user_id,),
            )
            if profile and profile["date_of_birth"]:
                profile["date_of_birth"] = profile["date_of_birth"].isoformat()
            return profile
        finally:
            db.close()

    @staticmethod
    def update(user_id, name, email, date_of_birth, phone, address):
        db = Database()
        try:
            db.execute(
                """
                UPDATE users
                SET name = %s,
                    email = %s,
                    date_of_birth = %s,
                    phone = %s,
                    address = %s
                WHERE id = %s
                """,
                (name, email, date_of_birth, phone, address, user_id),
            )
        finally:
            db.close()
