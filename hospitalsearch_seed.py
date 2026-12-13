"""Seed the MediLink database with verified hospital search directory data.

Run standalone with: python seed_hospitals.py
"""

from app.models.database import Database

HOSPITAL_DIRECTORY_ROWS = [
    (
        "norvic",
        "Norvic International Hospital",
        "specialty",
        "Specialty Hospital",
        "Kathmandu",
        "Maternity Hospital Road, Thapathali, Kathmandu 44600",
        "+977-1-5970032",
        "Cardiology, Emergency & Multi-Specialty",
        "24/7 Emergency Care, Cardiac Catheterization Lab, ICU, Diagnostic Imaging & Outpatient Clinics.",
        "Open 24 Hours",
        1,
        27.690400,
        85.319600,
    ),
    (
        "national-trauma",
        "National Trauma Center",
        "trauma",
        "Trauma Center",
        "Kathmandu",
        "Mahankal, Tundikhel, Kathmandu 44600",
        "+977-1-4239161",
        "Acute Trauma & Emergency Surgery",
        "24/7 Trauma Resuscitation, Emergency Surgery, Orthopedics, ICU & Acute Care.",
        "Open 24 Hours",
        1,
        27.705600,
        85.315600,
    ),
    (
        "tuth",
        "Tribhuvan University Teaching Hospital (TUTH)",
        "general",
        "General Hospital",
        "Kathmandu",
        "Maharajgunj, Kathmandu 44600",
        "+977-1-4412505",
        "General Medicine, Surgery & Emergency",
        "24/7 Emergency, Internal Medicine, General Surgery, Extended Hospital Service & Specialist OPD.",
        "Open 24 Hours",
        1,
        27.744000,
        85.330000,
    ),
    (
        "grande",
        "Grande International Hospital",
        "specialty",
        "Specialty Hospital",
        "Kathmandu",
        "Dhapasi, Tokha, Kathmandu 44600",
        "+977-1-5159266",
        "Orthopedics, Cardiology & Critical Care",
        "24/7 Emergency & Trauma Team, Interventional Cardiology, Joint Replacement, ICU & Ambulance Support.",
        "Open 24 Hours",
        1,
        27.752400,
        85.325900,
    ),
    (
        "patan-hospital",
        "Patan Hospital (PAHS)",
        "general",
        "General Hospital",
        "Lalitpur",
        "Lagankhel, Lalitpur 44700",
        "+977-1-5445112",
        "General Medicine, Emergency & Teaching Care",
        "24/7 Emergency Care, ICU, Ambulance Service, General Medicine, Pediatrics & Outpatient Clinics.",
        "Open 24 Hours",
        1,
        27.668100,
        85.320600,
    ),
    (
        "bnb-hospital",
        "B&B Hospital",
        "trauma",
        "Trauma Center",
        "Lalitpur",
        "Gwarko, Lalitpur 44700",
        "+977-1-5970999",
        "Orthopedic Trauma & Multi-Specialty Care",
        "24/7 Emergency & Trauma Care, Orthopedics, Surgery, ICU & Diagnostic Imaging.",
        "Open 24 Hours",
        1,
        27.665000,
        85.334000,
    ),
    (
        "mediciti",
        "Nepal Mediciti Hospital",
        "specialty",
        "Specialty Hospital",
        "Lalitpur",
        "Bhaisepati, Lalitpur 44700",
        "+977-1-4217766",
        "Neurology, Oncology & Critical Care",
        "24/7 Emergency & ICU, Specialist OPD, Stroke & Neuro Care, Diagnostics & Ambulance Support.",
        "Open 24 Hours",
        1,
        27.660600,
        85.302500,
    ),
    (
        "manipal-pokhara",
        "Manipal Teaching Hospital",
        "general",
        "General Hospital",
        "Pokhara",
        "Phulbari / Pokhara-16, Kaski, Pokhara 33700",
        "+977-61-443387",
        "Tertiary Care, Emergency & Teaching Hospital",
        "24/7 Emergency Care, ICU, Ambulance Service, Outpatient Specialists & Diagnostic Labs.",
        "Open 24 Hours",
        1,
        28.238000,
        83.995600,
    ),
]


def ensure_hospital_search_table(db):
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS hospital_directory (
            id INT AUTO_INCREMENT PRIMARY KEY,
            slug VARCHAR(80) NOT NULL UNIQUE,
            name VARCHAR(150) NOT NULL,
            category VARCHAR(40) NOT NULL DEFAULT 'general',
            category_label VARCHAR(60) NOT NULL DEFAULT 'General Hospital',
            city VARCHAR(80) NOT NULL,
            address VARCHAR(255) NOT NULL,
            phone VARCHAR(40) NOT NULL,
            specialty VARCHAR(160) NOT NULL,
            services_summary TEXT NOT NULL,
            hours_text VARCHAR(80) NOT NULL DEFAULT 'Open 24 Hours',
            open_24_7 TINYINT(1) NOT NULL DEFAULT 1,
            lat DECIMAL(9, 6) NULL,
            lng DECIMAL(9, 6) NULL
        )
        """
    )


def seed_hospitals(verbose=True):
    db = Database()
    try:
        ensure_hospital_search_table(db)
        added = 0
        for row in HOSPITAL_DIRECTORY_ROWS:
            slug, name = row[0], row[1]
            if db.fetch_one(
                "SELECT id FROM hospital_directory WHERE slug = %s OR name = %s",
                (slug, name),
            ):
                continue
            db.execute(
                """
                INSERT INTO hospital_directory (
                    slug, name, category, category_label, city, address, phone,
                    specialty, services_summary, hours_text, open_24_7, lat, lng
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                row,
            )
            added += 1
        if verbose:
            print(
                f"added {added} hospital search records"
                if added
                else "hospital search records already seeded"
            )
        return added
    finally:
        db.close()


if __name__ == "__main__":
    seed_hospitals()