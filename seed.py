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

HEALTH_HISTORY_SAMPLES = [
    (
        "diagnosis",
        "Hypertension",
        "Stage 1 hypertension diagnosed during an annual check-up.",
        "Dr. Maya Shrestha",
        "2024-03-12",
    ),
    (
        "treatment",
        "Amlodipine 5 mg",
        "Once daily in the morning. Blood pressure reviewed after four weeks.",
        "Dr. Maya Shrestha",
        "2024-03-15",
    ),
    (
        "report",
        "Lipid profile",
        "Total cholesterol 210 mg/dL, LDL 130 mg/dL. Advised diet and exercise.",
        "MediLink Diagnostics",
        "2024-06-02",
    ),
    (
        "report",
        "Chest X-ray",
        "Clear lungs, normal heart size.",
        "MediLink Diagnostics",
        "2024-11-18",
    ),
    (
        "diagnosis",
        "Seasonal allergic rhinitis",
        "Mild symptoms during pollen season.",
        "Dr. Anil Karki",
        "2025-04-08",
    ),
    (
        "treatment",
        "Cetirizine 10 mg",
        "As needed during allergy season.",
        "Dr. Anil Karki",
        "2025-04-08",
    ),
]

TRAUMA_CENTERS = [
    (
        "National Trauma Center",
        "Mahankal, Kathmandu 44600",
        27.7056,
        85.3156,
        "+977-1-4219608",
        "Level I",
        1,
    ),
    (
        "Kirtipur Hospital Trauma Unit",
        "Kirtipur, Kathmandu 44618",
        27.6795,
        85.279,
        "+977-1-4331030",
        "Level II",
        1,
    ),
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

DRUG_INTERACTIONS = [
    ("Warfarin", "Aspirin", "high", "Taking warfarin with aspirin increases the risk of serious bleeding."),
    ("Warfarin", "Ibuprofen", "high", "NSAIDs like ibuprofen can raise the risk of bleeding when taken with warfarin."),
    ("Warfarin", "Ciprofloxacin", "high", "Ciprofloxacin can increase warfarin levels and the risk of bleeding."),
    ("Warfarin", "Metronidazole", "high", "Metronidazole can increase warfarin levels and the risk of bleeding."),
    ("Warfarin", "Paracetamol", "moderate", "Regular high-dose paracetamol may increase the effect of warfarin."),
    ("Aspirin", "Ibuprofen", "moderate", "Using both raises the risk of stomach bleeding and ibuprofen may reduce aspirin's effect."),
    ("Ibuprofen", "Naproxen", "moderate", "Using two NSAIDs together increases the risk of stomach and kidney problems."),
    ("Simvastatin", "Clarithromycin", "high", "Clarithromycin can raise simvastatin levels and the risk of severe muscle injury."),
    ("Atorvastatin", "Clarithromycin", "high", "Clarithromycin can raise atorvastatin levels and the risk of muscle injury."),
    ("Lisinopril", "Spironolactone", "high", "Combining these can cause dangerously high potassium levels."),
    ("Lisinopril", "Potassium Chloride", "high", "ACE inhibitors with potassium supplements can cause dangerously high potassium levels."),
    ("Losartan", "Spironolactone", "high", "Combining these can cause dangerously high potassium levels."),
    ("Sertraline", "Tramadol", "high", "Combining an SSRI with tramadol can cause serotonin syndrome."),
    ("Fluoxetine", "Tramadol", "high", "Combining an SSRI with tramadol can cause serotonin syndrome."),
    ("Clopidogrel", "Omeprazole", "moderate", "Omeprazole may reduce clopidogrel's ability to prevent blood clots."),
    ("Digoxin", "Amiodarone", "high", "Amiodarone can raise digoxin levels and cause heart rhythm problems."),
    ("Levothyroxine", "Calcium Carbonate", "moderate", "Calcium can reduce how well levothyroxine is absorbed."),
]

# first aid guidelines
FIRST_AID_GUIDES = [
    {
        "slug": "bleeding",
        "title": "Cuts and Bleeding",
        "category": "Injuries",
        "icon": "bandage",
        "description": "Learn how to clean minor wounds and control bleeding.",
        "introduction": "Cuts and wounds can happen unexpectedly. Knowing how to control bleeding and protect an injured area can help prevent further complications.",
        "warning": "Seek immediate medical assistance for heavy bleeding, deep wounds, embedded objects or bleeding that does not stop with direct pressure.",
        "steps": [
            "Wash your hands and use disposable gloves if available.",
            "Apply firm, direct pressure to the wound using clean gauze or cloth.",
            "Maintain pressure until the bleeding stops.",
            "Once bleeding is controlled, rinse minor wounds with clean running water.",
            "Cover the wound with a sterile dressing or clean bandage.",
            "Seek medical assistance if bleeding continues or the wound is deep.",
        ],
        "avoid": [
            "Do not remove deeply embedded objects.",
            "Do not repeatedly lift the dressing to check the wound.",
            "Do not ignore signs of infection.",
        ],
    },
    {
        "slug": "burns",
        "title": "Burns",
        "category": "Injuries",
        "icon": "flame",
        "description": "Learn how to provide immediate first aid for burns.",
        "introduction": "Burns can occur through heat, hot liquids, chemicals or electricity. Immediate and appropriate care can help reduce further skin damage.",
        "warning": "Seek urgent medical assistance for large, deep, chemical, electrical or facial burns, and burns affecting children.",
        "steps": [
            "Move the person away from the heat source if it is safe to do so.",
            "Cool the burn under cool or lukewarm running water for 20 minutes.",
            "Remove jewellery or loose clothing near the burned area before swelling develops.",
            "Do not remove clothing that is stuck to the burned skin.",
            "Cover the burn loosely with a sterile, non-fluffy dressing or clean cling film.",
            "Seek medical assistance for serious, large, deep or concerning burns.",
        ],
        "avoid": [
            "Do not apply ice or iced water directly to the burn.",
            "Do not apply butter, toothpaste, oil or creams to the burn.",
            "Do not burst blisters.",
            "Do not remove clothing stuck to the burned skin.",
        ],
    },
    {
        "slug": "cpr",
        "title": "CPR (Cardiopulmonary Resuscitation)",
        "category": "Emergency Situations",
        "icon": "heart-pulse",
        "description": "Understand the basic steps of cardiopulmonary resuscitation.",
        "introduction": "CPR is an emergency procedure used when someone is unresponsive and not breathing normally. Immediate action and emergency assistance are essential.",
        "warning": "An unresponsive person who is not breathing normally needs immediate emergency assistance.",
        "steps": [
            "Check the surrounding area to make sure it is safe.",
            "Check whether the person responds when you speak loudly and gently tap their shoulders.",
            "Check whether the person is breathing normally. If they are unresponsive and not breathing normally, act immediately.",
            "Call emergency services and ask someone to bring an Automated External Defibrillator (AED).",
            "Place the person on their back on a firm, flat surface.",
            "Place the heel of one hand in the centre of the chest and your other hand on top.",
            "Push hard and fast at a rate of 100–120 chest compressions per minute, approximately 5–6 cm deep for an adult.",
            "If trained, give 2 rescue breaths after every 30 chest compressions.",
            "Continue CPR until emergency professionals take over or the person shows signs of life.",
            "Follow the AED voice instructions when it becomes available.",
        ],
        "avoid": [
            "Do not delay CPR while waiting for an AED.",
            "Do not stop chest compressions unnecessarily.",
            "Do not perform CPR on a person who is responsive and breathing normally.",
        ],
    },
    {
        "slug": "choking",
        "title": "Choking",
        "category": "Emergency Situations",
        "icon": "wind",
        "description": "Learn what to do when someone is choking.",
        "introduction": "Choking happens when an object blocks the airway and prevents normal breathing. Severe choking is a life-threatening emergency.",
        "warning": "Severe choking requires immediate emergency assistance.",
        "steps": [
            "Ask the person whether they are choking and encourage them to cough if they can cough effectively.",
            "If coughing is ineffective, lean the person forward and give up to 5 firm back blows between the shoulder blades.",
            "If back blows do not clear the blockage, give up to 5 abdominal thrusts for an adult who is not pregnant.",
            "Alternate between 5 back blows and 5 abdominal thrusts until the blockage is cleared or emergency help arrives.",
            "Ask someone to call emergency services if the blockage does not clear.",
            "If the person becomes unresponsive, carefully lower them to the ground and begin CPR.",
            "For infants and pregnant people, use age-appropriate or medically appropriate choking first aid instead of abdominal thrusts.",
        ],
        "avoid": [
            "Do not leave a choking person alone.",
            "Do not give food or water while the person is choking.",
            "Do not perform a blind finger sweep inside the mouth.",
            "Do not give back blows to someone who is coughing effectively.",
        ],
    },
    {
        "slug": "fever",
        "title": "Fever",
        "category": "Medical Conditions",
        "icon": "thermometer",
        "description": "Learn how to manage fever and recognise warning signs.",
        "introduction": "Fever is an increase in body temperature that commonly occurs when the body is fighting an infection.",
        "warning": "Seek medical advice for fever in babies under three months, difficulty breathing, confusion, stiff neck, seizures, dehydration or worsening symptoms.",
        "steps": [
            "Check the person's temperature using a digital thermometer.",
            "Encourage the person to drink plenty of fluids to prevent dehydration.",
            "Allow the person to get enough rest and sleep.",
            "Keep the person comfortable by wearing lightweight clothing.",
            "Keep the room comfortably cool and well ventilated.",
            "Use appropriate fever medication according to medical advice or the product instructions.",
            "Seek medical advice if the fever persists, worsens or is accompanied by concerning symptoms.",
            "Seek urgent medical attention for a baby younger than 3 months with a temperature of 38°C or higher.",
        ],
        "avoid": [
            "Do not wrap the person in too many blankets.",
            "Do not use ice baths or cold-water baths to reduce fever.",
            "Do not ignore signs of dehydration.",
            "Do not give aspirin to children unless specifically directed by a doctor.",
        ],
    },
    {
        "slug": "seizures",
        "title": "Seizures",
        "category": "Medical Conditions",
        "icon": "brain",
        "description": "Learn how to keep someone safe during a seizure.",
        "introduction": "A seizure can cause sudden changes in movement, awareness and behaviour. Keeping the person safe during the episode is essential.",
        "warning": "Call emergency services if the seizure lasts more than five minutes, repeats without recovery, is the person's first seizure, causes serious injury or affects breathing.",
        "steps": [
            "Stay calm and remain with the person throughout the seizure.",
            "Move nearby dangerous objects and furniture away to prevent injuries.",
            "Place something soft and flat under the person's head for protection.",
            "Loosen tight clothing around the neck.",
            "Note the time when the seizure starts and monitor how long it lasts.",
            "When the seizure stops, check the person's breathing.",
            "If the person is breathing normally, place them in the recovery position when safe to do so.",
            "Stay with the person until they are fully recovered and seek medical assistance when needed.",
            "Call emergency services if the seizure lasts 5 minutes or longer, repeats without recovery, causes injury or affects breathing.",
        ],
        "avoid": [
            "Do not restrain the person's movements during a seizure.",
            "Do not put fingers, spoons or any objects inside their mouth.",
            "Do not give food, water or medication by mouth during a seizure.",
            "Do not leave the person alone until they have recovered.",
        ],
    },
]
HOSPITALS = [
    ("Norvic International Hospital", "Thapathali, Kathmandu 44600", "Kathmandu", "+977-1-5970032", 27.690400, 85.319600),
    ("Grande International Hospital", "Dhapasi, Kathmandu 44600", "Kathmandu", "+977-1-5159266", 27.752400, 85.325900),
    ("Bir Hospital", "Tundikhel, Kathmandu 44600", "Kathmandu", "+977-1-4221988", 27.704000, 85.313000),
    ("Teaching Hospital, Maharajgunj", "Maharajgunj, Kathmandu 44600", "Kathmandu", "+977-1-4412303", 27.744000, 85.330000),
    ("Patan Academy of Health Sciences", "Lagankhel, Lalitpur 44700", "Lalitpur", "+977-1-5522295", 27.668100, 85.320600),
    ("KIST Medical College", "Gwarko, Lalitpur 44700", "Lalitpur", "+977-1-5201680", 27.667000, 85.332000),
    ("Civil Service Hospital", "Minbhawan, Kathmandu 44600", "Kathmandu", "+977-1-4107000", 27.686000, 85.339000),
    ("B&B Hospital", "Gwarko, Lalitpur 44700", "Lalitpur", "+977-1-5006107", 27.665000, 85.334000),
]

DOCTOR_IMAGE = "/static/images/doctors/default-doctor.svg"

# (name, specialty, qualification, hospital, experience_years, fee_npr, available)
DOCTOR_ROWS = [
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
]


def _doctor_profile(name, specialty, qualification, hospital, years, fee_npr, available):
    """Fill the full doctor row from the compact search-page data."""
    fee_usd = max(10, round(fee_npr / 30))
    return {
        "full_name": name,
        "short_name": name,
        "specialty": specialty,
        "qualification": qualification,
        "hospital": hospital,
        "experience_years": years,
        "experience_label": f"{years} years experience",
        "available": available,
        "rating": 4.8,
        "review_count": 0,
        "nmc_reg_no": f"NMC-{years:02d}{fee_npr}",
        "license_no": f"LIC-{fee_npr}-{years}",
        "languages": "English, Nepali",
        "bio": f"{name} is a {specialty.lower()} specialist practising at {hospital}.",
        "image_url": DOCTOR_IMAGE,
        "opd_fee_usd": fee_usd,
        "opd_fee_npr": fee_npr,
        "followup_fee_usd": max(5, round(fee_usd * 0.6)),
        "followup_fee_npr": round(fee_npr * 0.6),
        "followup_days": 10,
        "clinic_department": "Outpatient Department",
        "clinic_phone_primary": "",
        "clinic_phone_local": "",
        "clinic_hours": "Sun-Fri, 9:00 AM - 4:00 PM",
        "specialties": [specialty],
        "education": [("graduation-cap", part.strip()) for part in qualification.split(",")],
        "insurances": [],
        "reviews": [],
    }


DOCTORS = [_doctor_profile(*row) for row in DOCTOR_ROWS]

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
                "INSERT INTO hospitals "
                "(name, facility_type, address, city, phone, latitude, longitude) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (name, "hospital", address, city, phone, lat, lng),
            )

        doctor_columns = (
            "hospital_id, full_name, short_name, specialty, qualification, rating, "
            "review_count, experience_years, experience_label, nmc_reg_no, license_no, "
            "languages, bio, image_url, opd_fee_usd, opd_fee_npr, followup_fee_usd, "
            "followup_fee_npr, followup_days, clinic_department, "
            "clinic_phone_primary, clinic_phone_local, clinic_hours, available"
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
                    "%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        hospital["id"],
                        doc["full_name"],
                        doc["short_name"],
                        doc["specialty"],
                        doc["qualification"],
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
                        doc["available"],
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


def seed_trauma_centers():
    """Seed the sample trauma centers shown on the facility map."""
    db = Database()
    try:
        added = 0
        for name, address, lat, lng, phone, level, is_24_7 in TRAUMA_CENTERS:
            if db.fetch_one(
                "SELECT id FROM trauma_centers WHERE name = %s", (name,)
            ):
                continue
            db.execute(
                "INSERT INTO trauma_centers "
                "(name, address, latitude, longitude, phone, trauma_level, emergency_24_7) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (name, address, lat, lng, phone, level, is_24_7),
            )
            added += 1

        if added:
            print(f"added {added} trauma centers")
        else:
            print("trauma centers already seeded")
    finally:
        db.close()
def seed_first_aid_guides():
    """Insert missing first aid guides and their steps."""
    db = Database()
    try:
        for guide in FIRST_AID_GUIDES:
            row = db.fetch_one(
                "SELECT guide_id FROM first_aid_guides WHERE slug = %s",
                (guide["slug"],),
            )
            if row:
                guide_id = row["guide_id"]
            else:
                guide_id = db.execute(
                    "INSERT INTO first_aid_guides "
                    "(slug, title, category, icon, description, introduction, warning) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (
                        guide["slug"],
                        guide["title"],
                        guide["category"],
                        guide["icon"],
                        guide["description"],
                        guide["introduction"],
                        guide["warning"],
                    ),
                )

            if db.fetch_one(
                "SELECT item_id FROM first_aid_guide_items WHERE guide_id = %s LIMIT 1",
                (guide_id,),
            ):
                continue

            for order, content in enumerate(guide["steps"], start=1):
                db.execute(
                    "INSERT INTO first_aid_guide_items "
                    "(guide_id, item_type, item_order, content) VALUES (%s, 'step', %s, %s)",
                    (guide_id, order, content),
                )
            for order, content in enumerate(guide["avoid"], start=1):
                db.execute(
                    "INSERT INTO first_aid_guide_items "
                    "(guide_id, item_type, item_order, content) VALUES (%s, 'avoid', %s, %s)",
                    (guide_id, order, content),
                )

        print("first aid guides are seeded")
    finally:
        db.close()

def seed_drug_interactions():
    """Seed the reference interaction rules used by the conflict checker."""
    db = Database()
    try:
        added = 0
        for drug_a, drug_b, severity, description in DRUG_INTERACTIONS:
            if db.fetch_one(
                "SELECT id FROM drug_interactions WHERE drug_a = %s AND drug_b = %s",
                (drug_a, drug_b),
            ):
                continue
            db.execute(
                "INSERT INTO drug_interactions (drug_a, drug_b, severity, description) "
                "VALUES (%s, %s, %s, %s)",
                (drug_a, drug_b, severity, description),
            )
            added += 1

        if added:
            print(f"added {added} drug interaction rules")
        else:
            print("drug interaction rules already seeded")
    finally:
        db.close()

def seed_drug_interactions():
    """Seed the reference interaction rules used by the conflict checker."""
    db = Database()
    try:
        added = 0
        for drug_a, drug_b, severity, description in DRUG_INTERACTIONS:
            if db.fetch_one(
                "SELECT id FROM drug_interactions WHERE drug_a = %s AND drug_b = %s",
                (drug_a, drug_b),
            ):
                continue
            db.execute(
                "INSERT INTO drug_interactions (drug_a, drug_b, severity, description) "
                "VALUES (%s, %s, %s, %s)",
                (drug_a, drug_b, severity, description),
            )
            added += 1

        if added:
            print(f"added {added} drug interaction rules")
        else:
            print("drug interaction rules already seeded")
    finally:
        db.close()


def seed_health_history():
    """Insert sample health history records for the demo patient."""
    db = Database()
    try:
        user = db.fetch_one(
            "SELECT id FROM users WHERE email = %s", ("demo@medilink.com",)
        )
        if not user:
            print("demo user not found; skipping health history")
            return

        added = 0
        for record_type, title, description, provider, record_date in HEALTH_HISTORY_SAMPLES:
            if db.fetch_one(
                "SELECT id FROM health_history "
                "WHERE user_id = %s AND title = %s AND record_date = %s",
                (user["id"], title, record_date),
            ):
                continue
            db.execute(
                "INSERT INTO health_history "
                "(user_id, record_type, title, description, provider, record_date) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (user["id"], record_type, title, description, provider, record_date),
            )
            added += 1

        print(
            f"added {added} health history records"
            if added
            else "health history already seeded"
        )
    finally:
        db.close()


def main():
    Database.create_tables()
    seed_users()
    link_missing_patients()
    seed_doctors()
    seed_trauma_centers()
    seed_emergency_contacts()
    seed_drug_interactions()
    seed_first_aid_guides()
    seed_health_history()

    print("\nDemo logins:")
    for name, email, password, role in DEMO_USERS:
        print(f"  {email} / {password}")


if __name__ == "__main__":
    main()

def main():
    Database.create_tables()
    seed_users()
    link_missing_patients()
    seed_doctors()
    seed_trauma_centers()
    seed_emergency_contacts()
    seed_drug_interactions()
    seed_first_aid_guides()

    print("\nDemo logins:")
    for name, email, password, role in DEMO_USERS:
        print(f"  {email} / {password}")


if __name__ == "__main__":
    main()
