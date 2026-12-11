"""Seed the MediLink database with demo accounts, doctors, and emergency contacts.

Run with: python seed.py
"""

from datetime import date, timedelta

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

HOSPITALS = [
    ("City General Hospital", "18 Central Avenue, Central District", "Kathmandu", "+1 (555) 019-2831", 27.705600, 85.315600),
    ("Norvic International Hospital", "Thapathali, Kathmandu 44600", "Kathmandu", "+977-1-5970032", 27.690400, 85.319600),
    ("Grande International Hospital", "Dhapasi, Kathmandu 44600", "Kathmandu", "+977-1-5159266", 27.752400, 85.325900),
    ("Patan Hospital", "Lagankhel, Lalitpur 44700", "Lalitpur", "+977-1-5522266", 27.668100, 85.320600),
]

DOCTOR_IMAGE = "/static/images/doctors/default-doctor.svg"

DOCTORS = [
    {
        "hospital": "City General Hospital",
        "full_name": "Dr. Sarah Mitchell, MD",
        "short_name": "Dr. Sarah Mitchell",
        "specialty": "General Physician & Family Medicine",
        "rating": 4.9,
        "review_count": 184,
        "experience_years": 12,
        "experience_label": "12+ years experience",
        "nmc_reg_no": "124578",
        "license_no": "LIC-88902-MD",
        "languages": "English, Nepali, Hindi",
        "bio": "Dr. Mitchell is a board-certified General Physician dedicated to providing comprehensive and compassionate primary care. She specializes in preventive health, chronic disease management, and wellness counseling.",
        "image_url": "/static/images/doctors/dr_sarah_mitchell.svg",
        "opd_fee_usd": 50,
        "opd_fee_npr": 1500,
        "followup_fee_usd": 30,
        "followup_fee_npr": 900,
        "followup_days": 10,
        "clinic_department": "Outpatient Department, Floor 2",
        "clinic_phone_primary": "+1 (555) 019-2831",
        "clinic_phone_local": "01-4456789",
        "clinic_hours": "Mon-Fri, 8:00 AM - 5:00 PM",
        "specialties": ["Preventive Care", "Chronic Disease", "Routine Checkups", "Vaccinations"],
        "education": [
            ("graduation-cap", "Harvard Medical School"),
            ("shield-check", "Board Certified in Family Medicine"),
        ],
        "insurances": ["Blue Cross", "Aetna", "UnitedHealthcare", "Cigna"],
        "reviews": [
            ("John D.", 5, "Very attentive and caring... The staff is also very helpful."),
            ("Priya S.", 5, "Great experiences, really takes her time."),
            ("Marcus T.", 5, "Explained every lab result clearly and made me feel completely at ease."),
            ("Anjali K.", 5, "Prompt appointment, warm bedside manner, and thorough follow-up plan."),
        ],
    },
    {
        "hospital": "Norvic International Hospital",
        "full_name": "Dr. Aarav Shrestha, MD, DM",
        "short_name": "Dr. Aarav Shrestha",
        "specialty": "Senior Consultant Cardiologist",
        "rating": 4.8,
        "review_count": 142,
        "experience_years": 15,
        "experience_label": "15+ years experience",
        "nmc_reg_no": "108432",
        "license_no": "LIC-77410-CD",
        "languages": "English, Nepali, Hindi, Newari",
        "bio": "Dr. Shrestha is an experienced interventional cardiologist focusing on non-invasive cardiac diagnostics, hypertension care, and preventive heart health programs for adults and senior patients.",
        "image_url": "/static/images/doctors/dr_aarav_shrestha.svg",
        "opd_fee_usd": 65,
        "opd_fee_npr": 2000,
        "followup_fee_usd": 35,
        "followup_fee_npr": 1100,
        "followup_days": 14,
        "clinic_department": "Heart & Vascular Wing, Floor 3",
        "clinic_phone_primary": "+977-1-5970032",
        "clinic_phone_local": "01-5970045",
        "clinic_hours": "Sun-Fri, 9:00 AM - 4:30 PM",
        "specialties": ["Interventional Cardiology", "Echocardiography", "Hypertension Care", "Lipid Management"],
        "education": [
            ("graduation-cap", "Johns Hopkins University School of Medicine"),
            ("shield-check", "Fellowship in Interventional Cardiology"),
        ],
        "insurances": ["Blue Cross", "Cigna", "MetLife", "Nepal Life Care"],
        "reviews": [
            ("Ramesh B.", 5, "Extremely knowledgeable cardiologist. Listened carefully to my ECG history."),
            ("Sita M.", 5, "Adjusted my blood pressure medication smoothly with great results."),
            ("David L.", 4, "Very structured consultation and clear diet guidance."),
        ],
    },
    {
        "hospital": "Grande International Hospital",
        "full_name": "Dr. Elena Vance, MD",
        "short_name": "Dr. Elena Vance",
        "specialty": "Neurologist & Headache Specialist",
        "rating": 4.9,
        "review_count": 96,
        "experience_years": 10,
        "experience_label": "10+ years experience",
        "nmc_reg_no": "139204",
        "license_no": "LIC-92315-NR",
        "languages": "English, Nepali, Spanish",
        "bio": "Dr. Vance treats complex neurological disorders including chronic migraines, epilepsy, and post-stroke recovery with evidence-based therapies and patient-centered care plans.",
        "image_url": "/static/images/doctors/dr_elena_vance.svg",
        "opd_fee_usd": 60,
        "opd_fee_npr": 1800,
        "followup_fee_usd": 35,
        "followup_fee_npr": 1000,
        "followup_days": 10,
        "clinic_department": "Neurosciences Center, Floor 4",
        "clinic_phone_primary": "+977-1-5159266",
        "clinic_phone_local": "01-5159200",
        "clinic_hours": "Mon-Sat, 8:30 AM - 4:00 PM",
        "specialties": ["Migraine & Headache", "Epilepsy Care", "Stroke Rehabilitation", "Nerve Diagnostics"],
        "education": [
            ("graduation-cap", "Stanford University School of Medicine"),
            ("shield-check", "Board Certified in Clinical Neurology"),
        ],
        "insurances": ["Aetna", "UnitedHealthcare", "Blue Cross", "Himalayan Health"],
        "reviews": [
            ("Nisha P.", 5, "My chronic migraines improved dramatically after following her plan."),
            ("Kevin R.", 5, "Patient, thorough, and genuinely reassuring during a stressful time."),
        ],
    },
    {
        "hospital": "Patan Hospital",
        "full_name": "Dr. Rajesh Koirala, MS",
        "short_name": "Dr. Rajesh Koirala",
        "specialty": "Orthopedic & Joint Replacement Surgeon",
        "rating": 4.7,
        "review_count": 210,
        "experience_years": 14,
        "experience_label": "14+ years experience",
        "nmc_reg_no": "112985",
        "license_no": "LIC-64120-OR",
        "languages": "English, Nepali, Hindi",
        "bio": "Dr. Koirala specializes in minimally invasive joint reconstruction, sports ligament injuries, and orthopedic trauma rehabilitation, helping patients restore pain-free mobility.",
        "image_url": "/static/images/doctors/dr_rajesh_koirala.svg",
        "opd_fee_usd": 45,
        "opd_fee_npr": 1400,
        "followup_fee_usd": 25,
        "followup_fee_npr": 800,
        "followup_days": 10,
        "clinic_department": "Orthopedic Block B, Ground Floor",
        "clinic_phone_primary": "+977-1-5522266",
        "clinic_phone_local": "01-5521034",
        "clinic_hours": "Sun-Fri, 8:00 AM - 3:30 PM",
        "specialties": ["Joint Replacement", "Sports Injuries", "Fracture & Trauma Care", "Arthroscopy"],
        "education": [
            ("graduation-cap", "Tribhuvan University Institute of Medicine"),
            ("shield-check", "MS in Orthopedics & Trauma Surgery"),
        ],
        "insurances": ["Cigna", "Aetna", "Nepal Insurance"],
        "reviews": [
            ("Bikash G.", 5, "Guided my knee ACL recovery step by step. Walking comfortably again!"),
            ("Hannah W.", 5, "Honest advice and did not push unnecessary surgery."),
        ],
    },
]

SLOT_TIMES = ["09:00 AM", "10:30 AM", "01:30 PM", "03:30 PM"]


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


def seed_emergency_contacts(verbose=True):
    """Insert any missing emergency contacts. Safe to run on every startup."""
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

        if verbose:
            if added:
                print(f"added {added} emergency contacts")
            else:
                print("emergency contacts already seeded")

        return added
    finally:
        db.close()


def seed_doctors():
    """Seed hospitals, doctors, profile content, and upcoming appointment slots."""
    db = Database()
    try:
        for name, address, city, phone, lat, lng in HOSPITALS:
            if db.fetch_one("SELECT id FROM hospitals WHERE name = %s", (name,)):
                continue
            db.execute(
                "INSERT INTO hospitals (name, address, city, phone, lat, lng) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (name, address, city, phone, lat, lng),
            )

        doctor_columns = (
            "hospital_id, full_name, short_name, specialty, rating, review_count, "
            "experience_years, experience_label, nmc_reg_no, license_no, languages, "
            "bio, image_url, opd_fee_usd, opd_fee_npr, followup_fee_usd, "
            "followup_fee_npr, followup_days, clinic_department, "
            "clinic_phone_primary, clinic_phone_local, clinic_hours"
        )

        added_doctors = 0
        added_slots = 0
        today = date.today().isoformat()

        for doc in DOCTORS:
            hospital = db.fetch_one(
                "SELECT id FROM hospitals WHERE name = %s", (doc["hospital"],)
            )
            if not hospital:
                continue

            existing = db.fetch_one(
                "SELECT id FROM doctors WHERE full_name = %s", (doc["full_name"],)
            )
            if existing:
                doctor_id = existing["id"]
                db.execute(
                    "UPDATE doctors SET image_url = %s WHERE id = %s",
                    (doc.get("image_url", DOCTOR_IMAGE), doctor_id),
                )
            else:
                doctor_id = db.execute(
                    f"INSERT INTO doctors ({doctor_columns}) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, "
                    "%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        hospital["id"],
                        doc["full_name"],
                        doc["short_name"],
                        doc["specialty"],
                        doc["rating"],
                        doc["review_count"],
                        doc["experience_years"],
                        doc["experience_label"],
                        doc["nmc_reg_no"],
                        doc["license_no"],
                        doc["languages"],
                        doc["bio"],
                        doc.get("image_url", DOCTOR_IMAGE),
                        doc["opd_fee_usd"],
                        doc["opd_fee_npr"],
                        doc["followup_fee_usd"],
                        doc["followup_fee_npr"],
                        doc["followup_days"],
                        doc["clinic_department"],
                        doc["clinic_phone_primary"],
                        doc["clinic_phone_local"],
                        doc["clinic_hours"],
                    ),
                )
                added_doctors += 1

            for tag in doc["specialties"]:
                if not db.fetch_one(
                    "SELECT id FROM doctor_specialties WHERE doctor_id = %s AND tag_name = %s",
                    (doctor_id, tag),
                ):
                    db.execute(
                        "INSERT INTO doctor_specialties (doctor_id, tag_name) VALUES (%s, %s)",
                        (doctor_id, tag),
                    )

            for icon, text in doc["education"]:
                if not db.fetch_one(
                    "SELECT id FROM doctor_education WHERE doctor_id = %s AND credential_text = %s",
                    (doctor_id, text),
                ):
                    db.execute(
                        "INSERT INTO doctor_education (doctor_id, icon_name, credential_text) "
                        "VALUES (%s, %s, %s)",
                        (doctor_id, icon, text),
                    )

            for insurance in doc["insurances"]:
                if not db.fetch_one(
                    "SELECT id FROM doctor_insurances WHERE doctor_id = %s AND insurance_name = %s",
                    (doctor_id, insurance),
                ):
                    db.execute(
                        "INSERT INTO doctor_insurances (doctor_id, insurance_name) "
                        "VALUES (%s, %s)",
                        (doctor_id, insurance),
                    )

            for patient_name, rating, comment in doc["reviews"]:
                if not db.fetch_one(
                    "SELECT id FROM doctor_reviews WHERE doctor_id = %s AND patient_name = %s",
                    (doctor_id, patient_name),
                ):
                    db.execute(
                        "INSERT INTO doctor_reviews (doctor_id, patient_name, rating, comment) "
                        "VALUES (%s, %s, %s, %s)",
                        (doctor_id, patient_name, rating, comment),
                    )

            has_future_slots = db.fetch_one(
                "SELECT id FROM doctor_slots WHERE doctor_id = %s AND slot_date >= %s LIMIT 1",
                (doctor_id, today),
            )
            if not has_future_slots:
                for offset in range(1, 5):
                    day = date.today() + timedelta(days=offset)
                    for slot_time in SLOT_TIMES:
                        db.execute(
                            "INSERT INTO doctor_slots "
                            "(doctor_id, slot_month, slot_day, slot_month_short, slot_date, slot_time) "
                            "VALUES (%s, %s, %s, %s, %s, %s)",
                            (
                                doctor_id,
                                day.strftime("%B"),
                                str(day.day),
                                day.strftime("%b"),
                                day.isoformat(),
                                slot_time,
                            ),
                        )
                        added_slots += 1

        print(
            f"doctors: {len(DOCTORS)} available "
            f"({added_doctors} added, {added_slots} slots added)"
        )
    finally:
        db.close()


def main():
    Database.create_tables()
    seed_users()
    link_missing_patients()
    seed_doctors()
    seed_emergency_contacts()

    print("\nDemo logins:")
    for name, email, password, role in DEMO_USERS:
        print(f"  {email} / {password}")


if __name__ == "__main__":
    main()
