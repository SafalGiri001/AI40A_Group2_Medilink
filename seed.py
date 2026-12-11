"""Seed the database with sample data for the Doctor Search page."""

from app.models.database import Database

SPECIALTIES = (
    "Cardiology",
    "Neurology",
    "Pediatrics",
    "Orthopedics",
    "Dermatology",
    "General Medicine",
    "ENT",
)


def main():
    """Open a connection and run every seeding step."""
    db = Database()
    try:
        seed(db)
    finally:
        db.close()


def seed(db):
    """Create the tables and insert the sample data."""
    create_tables(db)
    insert_specialties(db)


def insert_specialties(db):
    """Insert the specialties the sample doctors belong to."""
    for specialty in SPECIALTIES:
        db.execute("INSERT INTO specialties (name) VALUES (%s)", (specialty,))


def create_tables(db):
    """Create the tables the Doctor Search page reads from."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS specialties (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(80) NOT NULL UNIQUE
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS doctors (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(120) NOT NULL,
            specialty VARCHAR(80) NOT NULL,
            qualification VARCHAR(160) NOT NULL,
            hospital VARCHAR(160) NOT NULL,
            experience_years INT NOT NULL DEFAULT 0,
            consultation_fee INT NOT NULL DEFAULT 0,
            available TINYINT(1) NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)


if __name__ == "__main__":
    main()
