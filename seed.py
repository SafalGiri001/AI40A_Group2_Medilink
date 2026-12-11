"""Seed the database with sample data for the Doctor Search page."""

from app.models.database import Database


def main():
    """Open a connection and run every seeding step."""
    db = Database()
    try:
        seed(db)
    finally:
        db.close()


def seed(db):
    """Create the tables and insert the sample data."""


if __name__ == "__main__":
    main()
