"""Seed canonical hospital and trauma center tables using explicit SQL.

Run with: python hospital_search_seed.py
"""

from app.models.database import Database

SQL_CREATE_HOSPITALS = """
CREATE TABLE IF NOT EXISTS hospitals (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    address VARCHAR(200) NOT NULL,
    city VARCHAR(80) NOT NULL,
    category VARCHAR(100) NOT NULL,
    phone VARCHAR(40) NOT NULL,
    is_24_7 TINYINT(1) NOT NULL DEFAULT 1,
    lat DECIMAL(9, 6) DEFAULT NULL,
    lng DECIMAL(9, 6) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uniq_hospital_name_city (name, city)
)
"""

SQL_CREATE_TRAUMA_CENTERS = """
CREATE TABLE IF NOT EXISTS trauma_centers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    address VARCHAR(255) NOT NULL,
    latitude DOUBLE NOT NULL,
    longitude DOUBLE NOT NULL,
    phone VARCHAR(40) DEFAULT NULL,
    trauma_level VARCHAR(40) DEFAULT NULL,
    emergency_24_7 TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"""

SQL_SELECT_HOSPITAL = """
SELECT id FROM hospitals WHERE name = %s AND city = %s LIMIT 1
"""

SQL_INSERT_HOSPITAL = """
INSERT INTO hospitals (name, address, city, category, phone, is_24_7, lat, lng)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""

SQL_SELECT_TRAUMA_CENTER = """
SELECT id FROM trauma_centers WHERE name = %s AND address = %s LIMIT 1
"""

SQL_INSERT_TRAUMA_CENTER = """
INSERT INTO trauma_centers (name, address, latitude, longitude, phone, trauma_level, emergency_24_7)
VALUES (%s, %s, %s, %s, %s, %s, %s)
"""

HOSPITAL_ROWS = [
    (
        "Norvic International Hospital",
        "Thapathali",
        "Kathmandu",
        "General & Multispecialty",
        "+977-1-5970032",
        1,
        27.6897,
        85.3186,
    ),
    (
        "Grande International Hospital",
        "Dhapasi",
        "Kathmandu",
        "Tertiary & Trauma",
        "+977-1-5159266",
        1,
        27.7469,
        85.3278,
    ),
    (
        "Patan Academy of Health Sciences",
        "Lagankhel",
        "Lalitpur",
        "Public Teaching Hospital",
        "+977-1-5522266",
        1,
        27.6683,
        85.3247,
    ),
]

TRAUMA_CENTER_ROWS = [
    (
        "National Trauma Center",
        "Mahankal, Kathmandu",
        27.7056,
        85.3156,
        "+977-1-4221119",
        "Level 1",
        1,
    ),
]


def run_seed():
    db = Database()
    try:
        db.execute(SQL_CREATE_HOSPITALS)
        db.execute(SQL_CREATE_TRAUMA_CENTERS)

        added_hospitals = 0
        for row in HOSPITAL_ROWS:
            existing = db.fetch_one(SQL_SELECT_HOSPITAL, (row[0], row[2]))
            if existing is None:
                db.execute(SQL_INSERT_HOSPITAL, row)
                added_hospitals += 1

        added_trauma = 0
        for row in TRAUMA_CENTER_ROWS:
            existing = db.fetch_one(SQL_SELECT_TRAUMA_CENTER, (row[0], row[1]))
            if existing is None:
                db.execute(SQL_INSERT_TRAUMA_CENTER, row)
                added_trauma += 1

        print(f"Seeded {added_hospitals} hospitals and {added_trauma} trauma centers.")
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()