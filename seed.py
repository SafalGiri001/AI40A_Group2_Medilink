
"""Insert or update the sample doctor and trauma center data."""

import argparse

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


DOCTORS = (
    ("Dr. Aarav Shrestha", "Cardiology", "MBBS, MD Cardiology", "Norvic International Hospital", 14, 1200, 1),
    ("Dr. Binita Gurung", "Cardiology", "MBBS, MD Cardiology", "Grande International Hospital", 9, 1000, 1),
    ("Dr. Prakash Adhikari", "Cardiology", "MBBS, MD Cardiology", "Bir Hospital", 18, 1400, 0),
    ("Dr. Sunita Maharjan", "Cardiology", "MBBS, MD Cardiology", "Teaching Hospital, Maharajgunj", 11, 1100, 1),
    ("Dr. Eshan Maharjan", "Neurology", "MBBS, DM Neurology", "Teaching Hospital, Maharajgunj", 16, 1500, 1),
    ("Dr. Rajeshwari Thapa", "Neurology", "MBBS, DM Neurology", "Norvic International Hospital", 12, 1350, 0),
    ("Dr. Bikram Karki", "Neurology", "MBBS, DM Neurology", "Bir Hospital", 7, 1250, 1),
    ("Dr. Deepika Rai", "Pediatrics", "MBBS, MD Pediatrics", "Patan Academy of Health Sciences", 7, 700, 1),
    ("Dr. Suman Bhattarai", "Pediatrics", "MBBS, MD Pediatrics", "KIST Medical College", 10, 750, 1),
    ("Dr. Anjali Shrestha", "Pediatrics", "MBBS, MD Pediatrics", "Civil Service Hospital", 5, 600, 0),
    ("Dr. Nirmal Tamang", "Pediatrics", "MBBS, MD Pediatrics", "B&B Hospital", 13, 800, 1),
    ("Dr. Chirag Thapa", "Orthopedics", "MBBS, MS Orthopedics", "B&B Hospital", 11, 900, 0),
    ("Dr. Santosh Yadav", "Orthopedics", "MBBS, MS Orthopedics", "Patan Academy of Health Sciences", 15, 1100, 1),
    ("Dr. Kabita Gurung", "Orthopedics", "MBBS, MS Orthopedics", "Teaching Hospital, Maharajgunj", 8, 850, 1),
    ("Dr. Roshani Shakya", "Dermatology", "MBBS, MD Dermatology", "Grande International Hospital", 9, 800, 1),
    ("Dr. Dipak Raj Pandey", "Dermatology", "MBBS, MD Dermatology", "Norvic International Hospital", 6, 700, 0),
    ("Dr. Shristi Maharjan", "Dermatology", "MBBS, MD Dermatology", "Civil Service Hospital", 12, 900, 1),
    ("Dr. Fabiola Shrestha", "General Medicine", "MBBS, MD Internal Medicine", "Civil Service Hospital", 5, 600, 1),
    ("Dr. Gaurav Adhikari", "General Medicine", "MBBS, MD Internal Medicine", "Bir Hospital", 12, 700, 0),
    ("Dr. Laxmi Tamang", "General Medicine", "MBBS, MD Internal Medicine", "KIST Medical College", 9, 650, 1),
    ("Dr. Mohan Prasad Sharma", "General Medicine", "MBBS, MD Internal Medicine", "Patan Academy of Health Sciences", 17, 750, 1),
    ("Dr. Ishwar Prasad Yadav", "ENT", "MBBS, MS ENT", "KIST Medical College", 8, 700, 1),
    ("Dr. Nisha Gurung", "ENT", "MBBS, MS ENT", "Grande International Hospital", 6, 650, 0),
    ("Dr. Ramesh Khadka", "ENT", "MBBS, MS ENT", "B&B Hospital", 14, 800, 1),
)


TRAUMA_CENTERS = (
    ("National Trauma Center", "Mahankal, Kathmandu 44600", 27.7056, 85.3156, "+977-1-4219608", "Level I", 1),
    ("Kirtipur Hospital Trauma Unit", "Kirtipur, Kathmandu 44618", 27.6795, 85.279, "+977-1-4331030", "Level II", 1),
    ("Bir Hospital Trauma Unit", "Tundikhel, Kathmandu 44600", 27.704, 85.313, "+977-1-4221988", "Level I", 1),
    ("TU Teaching Hospital Emergency", "Maharajgunj, Kathmandu 44600", 27.744, 85.33, "+977-1-4412303", "Level I", 1),
    ("Patan Hospital Emergency", "Lagankhel, Lalitpur 44700", 27.6681, 85.3206, "+977-1-5522266", "Level II", 1),
    ("Civil Service Hospital", "Minbhawan, Kathmandu 44600", 27.686, 85.339, "+977-1-4107000", "Level II", 1),
    ("Bhaktapur Hospital", "Bhaktapur 44800", 27.671, 85.429, None, "Level III", 1),
    ("Nepal Medical College", "Jorpati, Kathmandu 44600", 27.748, 85.376, "+977-1-4911008", "Level II", 0),
    ("KIST Medical College", "Gwarko, Lalitpur 44700", 27.667, 85.332, "+977-1-5201680", None, 1),
    ("Dhulikhel Hospital", "Dhulikhel, Kavre 45200", 27.621, 85.543, "+977-11-490497", "Level II", 1),
    ("Nepal Army Hospital", "Bhandarkhal, Kathmandu 44600", 27.712, 85.32, None, "Level III", 0),
    ("Police Hospital", "Maharajgunj, Kathmandu 44600", 27.742, 85.333, "+977-1-4412434", None, 1),
)


def insert_specialties(db):
    for specialty in SPECIALTIES:
        db.execute(
            "INSERT INTO specialties (name) VALUES (%s) AS new "
            "ON DUPLICATE KEY UPDATE name = new.name",
            (specialty,)
        )


def insert_doctors(db):
    for (name, specialty, qualification, hospital,
            experience_years, consultation_fee, available) in DOCTORS:

        db.execute(
            """
            INSERT INTO doctors (
                name, specialty, qualification, hospital,
                experience_years, consultation_fee, available
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s) AS new
            ON DUPLICATE KEY UPDATE
                qualification = new.qualification,
                hospital = new.hospital,
                experience_years = new.experience_years,
                consultation_fee = new.consultation_fee,
                available = new.available
            """,
            (name, specialty, qualification, hospital,
             experience_years, consultation_fee, available)
        )


def insert_trauma_centers(db):
    for (name, address, latitude, longitude,
            phone, trauma_level, emergency_24_7) in TRAUMA_CENTERS:

        db.execute(
            """
            INSERT INTO trauma_centers (
                name, address, latitude, longitude,
                phone, trauma_level, emergency_24_7
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s) AS new
            ON DUPLICATE KEY UPDATE
                address = new.address,
                latitude = new.latitude,
                longitude = new.longitude,
                phone = new.phone,
                trauma_level = new.trauma_level,
                emergency_24_7 = new.emergency_24_7
            """,
            (name, address, latitude, longitude, phone,
             trauma_level, emergency_24_7)
        )


def clear_tables(db):
    """Remove every seeded row. Only called when --reset is passed."""
    db.execute("DELETE FROM doctors")
    db.execute("DELETE FROM trauma_centers")
    db.execute("DELETE FROM specialties")


def seed(db, reset=False):
    if reset:
        clear_tables(db)

    insert_specialties(db)
    insert_doctors(db)
    insert_trauma_centers(db)

    print(
        f"Seeded {len(DOCTORS)} doctors, "
        f"{len(SPECIALTIES)} specialties and "
        f"{len(TRAUMA_CENTERS)} trauma centers."
    )


def seed_database(reset=False):
    """Create any missing tables, then insert or update the sample data."""
    Database.create_tables()

    db = Database()

    try:
        seed(db, reset=reset)
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete the seeded doctors, specialties and trauma centers first.",
    )
    seed_database(reset=parser.parse_args().reset)


if __name__ == "__main__":
    main()
