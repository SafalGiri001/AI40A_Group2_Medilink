"""Seed the MediLink database with demo accounts and emergency contacts.

Run with: python seed.py
"""

from app.models.database import Database
from app.models.user_model import UserModel

DEMO_USERS = [
    ("Demo Patient", "demo@medilink.com", "Demo1234", "user"),
    ("Test Patient", "test@medilink.com", "Test1234", "user"),
]

EMERGENCY_CONTACTS = [
    (
        "Ambulance Services",
        1,
        [
            ("National Ambulance Service", "24/7 emergency medical transport", "102", 1),
            ("Red Cross Ambulance", "Emergency and medical transport", "4228094", 2),
            ("Air Rescue Ambulance", "Critical air rescue and transport", "1142", 3),
        ],
    ),
    (
        "Emergency & Trauma Care",
        2,
        [
            ("Emergency Trauma Center", "Acute trauma and surgical care", "4221119", 1),
            ("24/7 Cardiac Emergency", "Immediate cardiac care and support", "4412505", 2),
            ("Pediatric Emergency Ward", "Specialized pediatric urgent care", "4411550", 3),
        ],
    ),
    (
        "Blood & Poison Control",
        3,
        [
            ("Central Blood Bank", "24/7 blood and plasma services", "4288485", 1),
            ("Poison Control Helpline", "Emergency poison and toxicity support", "1166", 2),
            ("24/7 Medical Helpline", "Instant medical advice and support", "1115", 3),
        ],
    ),
]


def seed_users():
    db = Database()
    try:
        for name, email, password, role in DEMO_USERS:
            if db.fetch_one("SELECT id FROM users WHERE email = %s", (email,)):
                print(f"skip  {email} (already exists)")
                continue

            user_id = UserModel(name, email, password, role).save()
            print(f"added {email} (user id={user_id})")
    finally:
        db.close()


def link_missing_patients():
    """Give every non-admin user a patient row if they do not have one."""
    db = Database()
    try:
        users = db.fetch_all(
            """
            SELECT u.id, u.name, u.email
            FROM users u
            LEFT JOIN patients p ON p.user_id = u.id
            WHERE p.id IS NULL AND u.role != 'admin'
            """
        )
        for user in users:
            db.execute(
                "INSERT INTO patients (user_id, patient_code, full_name, email) "
                "VALUES (%s, %s, %s, %s)",
                (
                    user["id"],
                    f"ML-{user['id']:05d}",
                    user["name"],
                    user["email"],
                ),
            )
            print(f"linked patient for {user['email']}")
        if not users:
            print("all users already have a patient record")
    finally:
        db.close()


def seed_emergency_contacts():
    db = Database()
    try:
        added = 0
        for category, category_order, items in EMERGENCY_CONTACTS:
            for title, description, phone, item_order in items:
                if db.fetch_one(
                    "SELECT id FROM emergency_contacts WHERE category = %s AND title = %s",
                    (category, title),
                ):
                    continue

                db.execute(
                    "INSERT INTO emergency_contacts "
                    "(category, title, description, phone, category_order, item_order) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (category, title, description, phone, category_order, item_order),
                )
                added += 1

        if added:
            print(f"added {added} emergency contacts")
        else:
            print("emergency contacts already seeded")
    finally:
        db.close()

HOSPITAL_DIRECTORY_ROWS = [
    (
        "norvic-international-hospital",
        "Norvic International Hospital",
        "specialty",
        "Specialty Hospital",
        "Kathmandu",
        "Maternity Hospital Road, Thapathali, Kathmandu",
        "+977-1-5970032",
        "Cardiology, Emergency & Multi-Specialty",
        "24/7 Emergency, ICU, Diagnostics, Surgery",
        "Open 24 Hours",
        True,
        27.6897,
        85.3186,
    ),
    (
        "national-trauma-center",
        "National Trauma Center",
        "trauma",
        "Trauma Center",
        "Kathmandu",
        "Mahankal, Kathmandu",
        "+977-1-4239161",
        "Trauma & Orthopedic Emergency",
        "24/7 Trauma Care, Emergency Surgery, X-Ray & CT",
        "Open 24 Hours",
        True,
        27.7056,
        85.3144,
    ),
]


def seed_hospitals():
    db = Database()
    try:
        added = 0
        for row in HOSPITAL_DIRECTORY_ROWS:
            slug, name = row[0], row[1]
            if db.fetch_one(
                "SELECT id FROM hospital_directory WHERE slug = %s OR name = %s",
                (slug, name),
            ):
                print(f"skip  {name} (already exists)")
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
            print(f"added {name}")
            added += 1

        if not added:
            print("hospital search records already seeded")
    finally:
        db.close()


def main():
    Database.create_tables()
    seed_users()
    link_missing_patients()
    seed_emergency_contacts()
    seed_hospitals()

    print("\nDemo logins:")
    for name, email, password, role in DEMO_USERS:
        print(f"  {email} / {password}")


if __name__ == "__main__":
    main()
