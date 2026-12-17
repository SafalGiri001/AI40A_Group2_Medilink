import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from app.models.base_model import BaseModel


class TestModel(BaseModel):
    @property
    def table(self):
        return "users"


if __name__ == "__main__":
    model = TestModel()
    print("Table:", model.table)
    print("Total:", model.count_all())

    user_by_id = model.find_by_id(1)
    print("By id:", user_by_id["name"] if user_by_id else "No user with id=1")

    lookup_email = config.ADMIN_EMAIL or "admin@example.com"
    user_by_email = model.find_by("email", lookup_email)
    print("By email:", user_by_email["role"] if user_by_email else f"No user for {lookup_email}")

    all_rows = model.find_all()
    print("All:", [row["email"] for row in all_rows])
