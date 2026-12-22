"""Create the MediLink database tables and the administrator account."""

from app.models import Database


def main():
    Database.create_tables()
    print("Database tables are ready.")


if __name__ == "__main__":
    main()
