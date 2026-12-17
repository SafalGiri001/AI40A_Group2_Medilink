"""Seed the MediLink database with demo accounts, doctors, and emergency contacts.

Run with: python seed.py
"""

from datetime import date, timedelta
import json

from app.models.database import Database
from app.models.user_model import UserModel

DEMO_USERS = [
    ("Demo Patient", "demo@medilink.com", "Demo1234", "user"),
    ("Test Patient", "test@medilink.com", "Test1234", "user"),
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

# Rich directory entries for the hospital search page. Existing rows are
# updated in place; missing facilities are inserted.
FACILITIES = [
    {
        "name": "Norvic International Hospital",
        "facility_type": "hospital",
        "address": "Thapathali, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-5970032",
        "lat": 27.6904,
        "lng": 85.3196,
        "specialty": "Multi-specialty & cardiac care",
        "services": ["Cardiology", "Cardiac surgery", "Emergency", "ICU", "Diagnostics"],
        "hours_badge": "OPD 7 days · Emergency 24h",
        "er_hours": "Open 24 hours",
        "tags": "Cardiac · Emergency · ICU",
    },
    {
        "name": "Grande International Hospital",
        "facility_type": "hospital",
        "address": "Tokha, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-5159266",
        "lat": 27.7524,
        "lng": 85.3259,
        "specialty": "Multi-specialty & emergency care",
        "services": ["Emergency", "Orthopedics", "Neurology", "ICU", "Radiology"],
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "tags": "Emergency · Multi-specialty · ICU",
    },
    {
        "name": "Bir Hospital",
        "facility_type": "hospital",
        "address": "Tundikhel, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-5321119",
        "lat": 27.704,
        "lng": 85.313,
        "specialty": "Government tertiary hospital",
        "services": ["Emergency", "Surgery", "General medicine", "Blood bank"],
        "hours_badge": "OPD Mon–Fri 9:00 AM–1:00 PM · ER 24h",
        "er_hours": "Open 24 hours",
        "tags": "Government · Emergency · Trauma",
    },
    {
        "name": "Teaching Hospital, Maharajgunj",
        "facility_type": "hospital",
        "address": "Maharajgunj, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-4512505",
        "lat": 27.744,
        "lng": 85.33,
        "specialty": "Tertiary teaching hospital",
        "services": ["Emergency", "Cardiology", "Neurology", "Oncology", "Transplant"],
        "hours_badge": "OPD Mon–Fri 8:00 AM–2:30 PM · ER 24h",
        "er_hours": "Open 24 hours",
        "tags": "Teaching · Emergency · Multi-specialty",
    },
    {
        "name": "Patan Academy of Health Sciences",
        "facility_type": "hospital",
        "address": "Lagankhel, Lalitpur 44700",
        "city": "Lalitpur",
        "phone": "+977-1-5445112",
        "lat": 27.6681,
        "lng": 85.3206,
        "specialty": "Academy hospital & emergency",
        "services": ["Emergency", "Pediatrics", "Orthopedics", "Maternity"],
        "hours_badge": "OPD Sun–Fri 8:00 AM–4:00 PM · ER 24h",
        "er_hours": "Open 24 hours",
        "tags": "Emergency · Maternity · Teaching",
    },
    {
        "name": "KIST Medical College",
        "facility_type": "hospital",
        "address": "KIST Hospital Road, Imadol, Lalitpur 44700",
        "city": "Lalitpur",
        "phone": "+977-1-5201496",
        "lat": 27.667,
        "lng": 85.332,
        "specialty": "Teaching hospital & emergency",
        "services": ["Emergency", "General medicine", "Orthopedics", "Diagnostics"],
        "hours_badge": "OPD 8:00 AM–5:00 PM · ER 24h",
        "er_hours": "Open 24 hours",
        "tags": "Emergency · Teaching · Diagnostics",
    },
    {
        "name": "Civil Service Hospital",
        "facility_type": "hospital",
        "address": "Minbhawan Marg, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-4107000",
        "lat": 27.686,
        "lng": 85.339,
        "specialty": "Government multi-specialty hospital",
        "services": ["Emergency", "Cardiology", "Dermatology", "ICU"],
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "tags": "Government · Emergency · ICU",
    },
    {
        "name": "B&B Hospital",
        "facility_type": "hospital",
        "address": "Gwarko, Lalitpur 44700",
        "city": "Lalitpur",
        "phone": "+977-1-5970999",
        "lat": 27.665,
        "lng": 85.334,
        "specialty": "Multi-specialty & orthopedic care",
        "services": ["Emergency", "Orthopedics", "Pediatrics", "ICU"],
        "hours_badge": "OPD 8:30 AM–1:00 PM · ER 24h",
        "er_hours": "Open 24 hours",
        "tags": "Emergency · Orthopedics · ICU",
    },
    {
        "name": "Kathmandu Model Hospital",
        "facility_type": "hospital",
        "address": "Red Cross Marg, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-5340806",
        "lat": 27.7055,
        "lng": 85.3168,
        "specialty": "General & emergency care",
        "services": ["Emergency", "Surgery", "Maternity", "Dental"],
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "tags": "Emergency · Surgery · Maternity",
    },
    {
        "name": "Om Hospital & Research Centre",
        "facility_type": "hospital",
        "address": "Chabahil, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-4566178",
        "lat": 27.7175,
        "lng": 85.3455,
        "specialty": "Multi-specialty & cardiac care",
        "services": ["Cardiology", "Emergency", "Orthopedics", "ICU"],
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "tags": "Cardiac · Emergency · ICU",
    },
    {
        "name": "Vayodha Hospital",
        "facility_type": "hospital",
        "address": "Balkhu, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-5385013",
        "lat": 27.6845,
        "lng": 85.2982,
        "specialty": "Multi-specialty & trauma care",
        "services": ["Emergency", "Trauma", "Orthopedics", "ICU"],
        "hours_badge": "Emergency 24h",
        "er_hours": "Open 24 hours",
        "tags": "Trauma · Emergency · Orthopedics",
    },
    {
        "name": "HAMS Hospital",
        "facility_type": "hospital",
        "address": "Mandikhatar Road, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-4377404",
        "lat": 27.7295,
        "lng": 85.3268,
        "specialty": "Multi-specialty hospital",
        "services": ["Emergency", "Cardiology", "Neurology", "Diagnostics"],
        "hours_badge": "OPD Sun–Fri 7:00 AM–7:00 PM · ER 24h",
        "er_hours": "Open 24 hours",
        "tags": "Emergency · Cardiology · Diagnostics",
    },
    {
        "name": "Nepal Police Hospital",
        "facility_type": "hospital",
        "address": "Krishnadhara Marga, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-4412430",
        "lat": 27.739,
        "lng": 85.331,
        "specialty": "General hospital & emergency",
        "services": ["Emergency", "Orthopedics", "Surgery", "Physiotherapy"],
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "tags": "Emergency · Surgery · Orthopedics",
    },
    {
        "name": "Shahid Gangalal National Heart Centre",
        "facility_type": "hospital",
        "address": "Bansbari, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-4371322",
        "lat": 27.7342,
        "lng": 85.3338,
        "specialty": "Cardiac specialty hospital",
        "services": ["Cardiology", "Cardiac surgery", "ICU", "Diagnostics"],
        "hours_badge": "OPD Sun–Fri 8:00 AM–5:00 PM · ER 24h",
        "er_hours": "Open 24 hours",
        "tags": "Cardiac · Surgery · ICU",
    },
    {
        "name": "Sukraraj Tropical & Infectious Disease Hospital",
        "facility_type": "hospital",
        "address": "Teku, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-5353395",
        "lat": 27.6948,
        "lng": 85.3062,
        "specialty": "Tropical & infectious disease care",
        "services": ["Infectious disease", "Emergency", "Diagnostics", "Vaccination"],
        "hours_badge": "OPD Mon–Fri 9:00 AM–4:00 PM · ER 24h",
        "er_hours": "Open 24 hours",
        "tags": "Infectious disease · Emergency · Diagnostics",
    },
    {
        "name": "Paropakar Maternity & Women's Hospital",
        "facility_type": "hospital",
        "address": "Maternity Hospital Road, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-5353276",
        "lat": 27.6922,
        "lng": 85.3168,
        "specialty": "Maternity & women's health",
        "services": ["Maternity", "Gynecology", "Neonatal care", "Emergency"],
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "tags": "Maternity · Gynecology · Neonatal",
    },
    {
        "name": "Kathmandu Medical College Teaching Hospital",
        "facility_type": "hospital",
        "address": "Baburam Acharya Road, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-4598583",
        "lat": 27.6938,
        "lng": 85.3462,
        "specialty": "Teaching hospital & emergency",
        "services": ["Emergency", "Cardiology", "Neurology", "Pediatrics", "ICU"],
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "tags": "Teaching · Emergency · Multi-specialty",
    },
    {
        "name": "Alka Hospital",
        "facility_type": "hospital",
        "address": "Jawalakhel, Lalitpur 44700",
        "city": "Lalitpur",
        "phone": "+977-1-5970795",
        "lat": 27.672,
        "lng": 85.3115,
        "specialty": "Multi-specialty & emergency",
        "services": ["Emergency", "Cardiology", "Orthopedics", "Maternity"],
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "tags": "Emergency · Multi-specialty · Maternity",
    },
    {
        "name": "Nepal Mediciti Hospital",
        "facility_type": "hospital",
        "address": "Bhaisepati, Lalitpur 44700",
        "city": "Lalitpur",
        "phone": "+977-1-4217766",
        "lat": 27.6415,
        "lng": 85.3028,
        "specialty": "Tertiary multi-specialty hospital",
        "services": ["Emergency", "Cardiology", "Neurosciences", "Oncology", "ICU"],
        "hours_badge": "OPD Sun–Fri 8:00 AM–8:00 PM · ER 24h",
        "er_hours": "Open 24 hours",
        "tags": "Emergency · Oncology · ICU",
    },
    {
        "name": "Nepal Cancer Hospital & Research Centre",
        "facility_type": "hospital",
        "address": "Harisiddhi, Lalitpur 44700",
        "city": "Lalitpur",
        "phone": "+977-980-3001333",
        "lat": 27.6362,
        "lng": 85.3448,
        "specialty": "Cancer specialty hospital",
        "services": ["Oncology", "Radiation therapy", "Chemotherapy", "Diagnostics"],
        "hours_badge": "OPD 9:00 AM–5:00 PM · ER 24h",
        "er_hours": "Open 24 hours",
        "tags": "Cancer · Oncology · Diagnostics",
    },
    {
        "name": "Bhaktapur Hospital",
        "facility_type": "hospital",
        "address": "Dattatreya, Bhaktapur 44800",
        "city": "Bhaktapur",
        "phone": "+977-1-6610798",
        "lat": 27.671,
        "lng": 85.4298,
        "specialty": "Government general hospital",
        "services": ["Emergency", "General medicine", "Surgery", "Maternity"],
        "hours_badge": "OPD 9:00 AM–3:00 PM · ER 24h",
        "er_hours": "Open 24 hours",
        "tags": "Government · Emergency · Surgery",
    },
    {
        "name": "Bhaktapur Cancer Hospital",
        "facility_type": "hospital",
        "address": "Dudhpati, Bhaktapur 44800",
        "city": "Bhaktapur",
        "phone": "+977-1-6611532",
        "lat": 27.6731739,
        "lng": 85.4197464,
        "specialty": "Cancer specialty hospital",
        "services": ["Oncology", "Surgery", "Chemotherapy", "Palliative care"],
        "hours_badge": "OPD Mon–Fri 8:30 AM–4:00 PM · ER 24h",
        "er_hours": "Open 24 hours",
        "tags": "Cancer · Oncology · Surgery",
    },
    {
        "name": "Siddhi Memorial Hospital",
        "facility_type": "hospital",
        "address": "Bhimsenthan, Adarsha Bus Stop, Bhaktapur 44800",
        "city": "Bhaktapur",
        "phone": "+977-1-5971442",
        "lat": 27.6715,
        "lng": 85.4243,
        "specialty": "Women's & children's hospital",
        "services": ["Maternity", "Pediatrics", "General medicine", "Diagnostics"],
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "tags": "Maternity · Pediatrics · Community",
    },
    {
        "name": "Madhyapur Hospital",
        "facility_type": "hospital",
        "address": "Thimi, Bhaktapur 44800",
        "city": "Bhaktapur",
        "phone": "+977-1-5093372",
        "lat": 27.6731296,
        "lng": 85.3868186,
        "specialty": "General & emergency hospital",
        "services": ["Emergency", "General medicine", "Orthopedics", "Diagnostics"],
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "tags": "Emergency · General medicine · Orthopedics",
    },
    {
        "name": "Kanti Children's Hospital",
        "facility_type": "hospital",
        "address": "Maharajgunj, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-4511550",
        "lat": 27.73472,
        "lng": 85.32861,
        "specialty": "Pediatric hospital & child emergency care",
        "services": ["Pediatrics", "Pediatric emergency", "Neonatal care", "Pediatric surgery", "Diagnostics"],
        "hours_badge": "OPD 9:00 AM - 3:00 PM · ER 24h",
        "er_hours": "Open 24 hours",
        "tags": "Pediatrics · Emergency · Referral hospital",
    },
    {
        "name": "Shree Birendra Hospital",
        "facility_type": "hospital",
        "address": "Chhauni Hospital Rd, Chhauni, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-4274019",
        "lat": 27.7086444,
        "lng": 85.2912134,
        "specialty": "Multi-specialty hospital (Nepali Army)",
        "services": ["Emergency", "Internal medicine", "Surgery", "Orthopedics", "Pediatrics", "Radiology"],
        "hours_badge": "Mon–Fri, Sun 7:00 AM–5:00 PM · Closed Sat",
        "er_hours": None,
        "tags": "Emergency · Multi-specialty · Nepali Army",
    },
    {
        "name": "Star Hospital",
        "facility_type": "hospital",
        "address": "Sanepa Height-2, Ring Road, Lalitpur 44700",
        "city": "Lalitpur",
        "phone": "+977-1-5450198",
        "lat": 27.6816645,
        "lng": 85.3028341,
        "specialty": "Multi-specialty hospital & emergency care",
        "services": ["Emergency", "Cardiology", "Orthopedics", "Neurosciences", "ICU", "Diagnostics"],
        "hours_badge": "OPD 8:00 AM - 8:00 PM · Emergency 24h",
        "er_hours": "Open 24 hours",
        "tags": "Emergency · Multi-specialty · 24/7",
    },
    {
        "name": "Jwalantha Pharmacy",
        "facility_type": "pharmacy",
        "address": "Sinamangal Road, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-4469521",
        "lat": 27.695575,
        "lng": 85.3532833,
        "specialty": "Community pharmacy & prescription medicines",
        "services": ["Prescription medicines", "OTC medicines", "Health essentials"],
        "hours_badge": "Open daily, 6:00 AM - 11:00 PM",
        "er_hours": None,
        "tags": "Pharmacy · Prescription · OTC",
    },
    {
        "name": "Jagat Aama Pharma",
        "facility_type": "pharmacy",
        "address": "Sinamangal Road, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-4468634",
        "lat": 27.6958368,
        "lng": 85.3526603,
        "specialty": "Community pharmacy & prescription medicines",
        "services": ["Prescription medicines", "OTC medicines", "Health essentials"],
        "hours_badge": "Open daily, 8:00 AM - 9:00 PM",
        "er_hours": None,
        "tags": "Pharmacy · Prescription · OTC",
    },
    {
        "name": "Sahayoginagar Pharmacy",
        "facility_type": "pharmacy",
        "address": "Sahayogi Nagar Marga, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-9803929919",
        "lat": 27.6793237,
        "lng": 85.339603,
        "specialty": "Community pharmacy & prescription medicines",
        "services": ["Prescription medicines", "OTC medicines", "Health essentials"],
        "hours_badge": "Open daily, 7:00 AM - 10:00 PM",
        "er_hours": None,
        "tags": "Pharmacy · Prescription · OTC",
    },
    {
        "name": "Akira Pharmacy",
        "facility_type": "pharmacy",
        "address": "Hattisar, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-4511568",
        "lat": 27.7151045,
        "lng": 85.3118533,
        "specialty": "Community pharmacy & prescription medicines",
        "services": ["Prescription medicines", "OTC medicines", "Health essentials"],
        "hours_badge": "Open daily, 8:00 AM - 9:30 PM",
        "er_hours": None,
        "tags": "Pharmacy · Prescription · OTC",
    },
    {
        "name": "Maun Man Pharmacy",
        "facility_type": "pharmacy",
        "address": "Maharajgunj Road, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-423645",
        "lat": 27.7350951,
        "lng": 85.3312561,
        "specialty": "24/7 pharmacy & prescription medicines",
        "services": ["Prescription medicines", "OTC medicines", "First aid", "Health essentials"],
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "tags": "Pharmacy · 24/7 · Prescription",
    },
    {
        "name": "Siphal Pharmacy",
        "facility_type": "pharmacy",
        "address": "Siphal, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-1-4464830",
        "lat": 27.7121296,
        "lng": 85.3405998,
        "specialty": "Community pharmacy & prescription medicines",
        "services": ["Prescription medicines", "OTC medicines", "Health essentials"],
        "hours_badge": "Hours not confirmed",
        "er_hours": None,
        "tags": "Pharmacy · Prescription · OTC",
    },
    {
        "name": "Norvic Pharmacia Jawalakhel Branch",
        "facility_type": "pharmacy",
        "address": "Chhwasa Galli, Jawalakhel, Lalitpur 44700",
        "city": "Lalitpur",
        "phone": "+977-9703052957",
        "lat": 27.675764,
        "lng": 85.3150595,
        "specialty": "Community pharmacy & prescription medicines",
        "services": ["Prescription medicines", "OTC medicines", "Health essentials"],
        "hours_badge": "Open daily, 6:00 AM - 9:00 PM",
        "er_hours": None,
        "tags": "Pharmacy · Prescription · OTC",
    },
    {
        "name": "Ahana Pharmacy",
        "facility_type": "pharmacy",
        "address": "Jawalakhel, Lalitpur 44700",
        "city": "Lalitpur",
        "phone": "+977-1-5550295",
        "lat": 27.674855,
        "lng": 85.3150185,
        "specialty": "Community pharmacy & prescription medicines",
        "services": ["Prescription medicines", "OTC medicines", "Health essentials"],
        "hours_badge": "Hours not confirmed",
        "er_hours": None,
        "tags": "Pharmacy · Prescription · OTC",
    },
    {
        "name": "Ezee Pharmacy",
        "facility_type": "pharmacy",
        "address": "KIST Marga, Gwarko, Lalitpur 44700",
        "city": "Lalitpur",
        "phone": "+977-1-5202572",
        "lat": 27.6636612,
        "lng": 85.3354145,
        "specialty": "Community pharmacy & prescription medicines",
        "services": ["Prescription medicines", "OTC medicines", "Health essentials"],
        "hours_badge": "Open daily, 7:30 AM - 8:30 PM",
        "er_hours": None,
        "tags": "Pharmacy · Prescription · OTC",
    },
    {
        "name": "Samragyee Pharmacy",
        "facility_type": "pharmacy",
        "address": "Gwarko-KIST Hospital Road, Imadol, Lalitpur 44700",
        "city": "Lalitpur",
        "phone": "+977-9851173827",
        "lat": 27.6636564,
        "lng": 85.3356874,
        "specialty": "Community pharmacy & prescription medicines",
        "services": ["Prescription medicines", "OTC medicines", "Health essentials"],
        "hours_badge": "Open daily, 7:00 AM - 9:00 PM",
        "er_hours": None,
        "tags": "Pharmacy · Prescription · OTC",
    },
    {
        "name": "SKY Pharmacy",
        "facility_type": "pharmacy",
        "address": "Hattiban, Lalitpur 44700",
        "city": "Lalitpur",
        "phone": "+977-9866540796",
        "lat": 27.6471891,
        "lng": 85.3368575,
        "specialty": "Community pharmacy & prescription medicines",
        "services": ["Prescription medicines", "OTC medicines", "Health essentials"],
        "hours_badge": "Open daily, 7:00 AM - 8:30 PM",
        "er_hours": None,
        "tags": "Pharmacy · Prescription · OTC",
    },
    {
        "name": "Siddhi Memorial Hospital Pharmacy",
        "facility_type": "pharmacy",
        "address": "Bhimsenthan, Adarsha Bus Stop, Bhaktapur 44800",
        "city": "Bhaktapur",
        "phone": "+977-1-5971442",
        "lat": 27.6715,
        "lng": 85.4243,
        "specialty": "Hospital pharmacy & 24/7 emergency medicines",
        "services": ["Prescription medicines", "OTC medicines", "Emergency medicines", "First aid"],
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "tags": "Pharmacy · 24/7 · Hospital pharmacy",
    },
    {
        "name": "Barahi Pharmacy",
        "facility_type": "pharmacy",
        "address": "Changunarayan Municipality Ward 5, Nagarkot Sadak, Bhaktapur 44800",
        "city": "Bhaktapur",
        "phone": "+977-9813866463",
        "lat": 27.671493,
        "lng": 85.42204,
        "specialty": "24/7 pharmacy & prescription medicines",
        "services": ["Prescription medicines", "OTC medicines", "First aid", "Health essentials"],
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "tags": "Pharmacy · 24/7 · Prescription",
    },
    {
        "name": "Aarambha Pharmacy",
        "facility_type": "pharmacy",
        "address": "Kaushaltar-Balkot, Bhaktapur 44800",
        "city": "Bhaktapur",
        "phone": "+977-9846468027",
        "lat": 27.6655633,
        "lng": 85.3668178,
        "specialty": "Community pharmacy & prescription medicines",
        "services": ["Prescription medicines", "OTC medicines", "Health essentials"],
        "hours_badge": "Open daily, 6:00 AM - 8:00 PM",
        "er_hours": None,
        "tags": "Pharmacy · Prescription · OTC",
    },
    {
        "name": "Nandikeshwor Pharmacy",
        "facility_type": "pharmacy",
        "address": "Suryabinayak Municipality Ward 8, Sipadol, Bhaktapur 44800",
        "city": "Bhaktapur",
        "phone": "+977-9843558202",
        "lat": 27.64632,
        "lng": 85.43529,
        "specialty": "Community pharmacy & prescription medicines",
        "services": ["Prescription medicines", "OTC medicines", "Health essentials"],
        "hours_badge": "Sun 7:00 AM - 8:00 PM · Mon-Sat 7:00 AM - 7:00 PM",
        "er_hours": None,
        "tags": "Pharmacy · Prescription · OTC",
    },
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


def seed_facilities():
    """Seed the hospital/pharmacy directory used by the hospital search page."""
    db = Database()
    try:
        added = 0
        enriched = 0
        for item in FACILITIES:
            services_json = json.dumps(item["services"])
            existing = db.fetch_one(
                """
                SELECT id, address, latitude, longitude, specialty, services,
                       hours_badge, er_hours, tags, phone
                FROM hospitals WHERE name = %s
                """,
                (item["name"],),
            )
            if existing:
                row_id = existing["id"]
                updates = {}
                if existing["phone"] != item["phone"]:
                    updates["phone"] = item["phone"]
                if existing["address"] != item["address"]:
                    updates["address"] = item["address"]
                if abs(float(existing["latitude"]) - item["lat"]) > 1e-6:
                    updates["latitude"] = item["lat"]
                if abs(float(existing["longitude"]) - item["lng"]) > 1e-6:
                    updates["longitude"] = item["lng"]
                if existing["specialty"] != item["specialty"]:
                    updates["specialty"] = item["specialty"]
                if not existing["services"]:
                    updates["services"] = services_json
                if item["hours_badge"] and existing["hours_badge"] != item["hours_badge"]:
                    updates["hours_badge"] = item["hours_badge"]
                if item["er_hours"] and (
                    item["hours_badge"] == "Open 24 hours" or not existing["er_hours"]
                ):
                    updates["er_hours"] = item["er_hours"]
                elif not item["er_hours"] and existing["er_hours"]:
                    updates["er_hours"] = None
                if not existing["tags"]:
                    updates["tags"] = item["tags"]
                if updates:
                    assignments = ", ".join(f"{col} = %s" for col in updates)
                    db.execute(
                        f"UPDATE hospitals SET {assignments} WHERE id = %s",
                        tuple(updates.values()) + (row_id,),
                    )
                    enriched += 1
                continue

            db.execute(
                """
                INSERT INTO hospitals
                    (name, facility_type, address, city, phone, latitude, longitude,
                     specialty, services, hours_badge, er_hours, tags)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    item["name"],
                    item["facility_type"],
                    item["address"],
                    item["city"],
                    item["phone"],
                    item["lat"],
                    item["lng"],
                    item["specialty"],
                    services_json,
                    item["hours_badge"],
                    item["er_hours"],
                    item["tags"],
                ),
            )
            added += 1

        print(f"facilities: {added} added, {enriched} enriched")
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


def main():
    Database.create_tables()
    seed_users()
    link_missing_patients()
    seed_doctors()
    seed_facilities()
    seed_trauma_centers()
    seed_emergency_contacts()
    seed_drug_interactions()

    print("\nDemo logins:")
    for name, email, password, role in DEMO_USERS:
        print(f"  {email} / {password}")


if __name__ == "__main__":
    main()
