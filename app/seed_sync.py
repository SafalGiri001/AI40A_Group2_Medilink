"""Keep the sample specialties, doctors and trauma centers in sync."""

from pymysql.err import ProgrammingError

from app.models.database import _connect


SEED_SPECIALTIES = (
    "Cardiology",
    "Neurology",
    "Pediatrics",
    "Orthopedics",
    "Dermatology",
    "General Medicine",
    "ENT",
)


SEED_DOCTORS = (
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


SEED_TRAUMA_CENTERS = (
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


LOCK_NAME = "medilink_seed_sync"


def _placeholders(values):
    return ",".join(["%s"] * len(values))


def _delete_rows_not_in_seed(cursor, table, names):
    cursor.execute(
        f"DELETE FROM {table} WHERE name NOT IN ({_placeholders(names)})",
        names,
    )


def sync_seed_data(reset=False):
    """Insert or update the sample rows in a single transaction.

    Rows that are not part of the sample data are deleted only when reset is True.
    """
    connection = _connect()

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT GET_LOCK(%s, 5) AS acquired", (LOCK_NAME,))

            if cursor.fetchone()["acquired"] != 1:
                return

            try:
                cursor.executemany(
                    "INSERT INTO specialties (name) VALUES (%s) AS new "
                    "ON DUPLICATE KEY UPDATE name = new.name",
                    [(name,) for name in SEED_SPECIALTIES],
                )

                cursor.executemany(
                    """
                    INSERT INTO doctors (
                        name, specialty, qualification, hospital,
                        experience_years, consultation_fee, available
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s) AS new
                    ON DUPLICATE KEY UPDATE
                        specialty = new.specialty,
                        qualification = new.qualification,
                        hospital = new.hospital,
                        experience_years = new.experience_years,
                        consultation_fee = new.consultation_fee,
                        available = new.available
                    """,
                    SEED_DOCTORS,
                )

                cursor.executemany(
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
                    SEED_TRAUMA_CENTERS,
                )

                if reset:
                    _delete_rows_not_in_seed(cursor, "specialties", list(SEED_SPECIALTIES))
                    _delete_rows_not_in_seed(cursor, "doctors", [row[0] for row in SEED_DOCTORS])
                    _delete_rows_not_in_seed(cursor, "trauma_centers", [row[0] for row in SEED_TRAUMA_CENTERS])

                connection.commit()
            except ProgrammingError as error:
                connection.rollback()

                if error.args[0] != 1146:
                    raise

                print("The seed tables do not exist yet. Run python setup_db.py first.")
            except Exception:
                connection.rollback()
                raise
            finally:
                cursor.execute("SELECT RELEASE_LOCK(%s)", (LOCK_NAME,))
    finally:
        connection.close()
