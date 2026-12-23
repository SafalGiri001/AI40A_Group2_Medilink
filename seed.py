"""Seed the MediLink database with demo accounts, doctors, and emergency contacts.

Run with: python seed.py [--reset]
"""

import argparse
import json
from datetime import date, timedelta

from app.models.database import Database
from app.models.trauma_center_model import TRAUMA_CAPABILITY_LABELS
from app.models.user_model import UserModel
from app.utils.facility_profiles import build_pharmacy_profile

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

CALENDAR_EVENT_SAMPLES = [
    {
        "day_offset": -12,
        "type": "appointment",
        "title": "Annual health check-up",
        "category": "Check-up",
        "start": "09:00",
        "end": "09:45",
        "provider": "Dr. Sunita Maharjan",
        "location": "City General Hospital, Kathmandu",
        "reminder": "1 day before",
        "status": "Completed",
        "notes": "Routine annual screening. Blood pressure and BMI were within the normal range.",
    },
    {
        "day_offset": -4,
        "type": "reminder",
        "title": "Take Vitamin D 1000 IU",
        "category": "Medicine",
        "start": "08:00",
        "end": "08:15",
        "provider": "Self-administered",
        "location": "Home",
        "reminder": "At time",
        "status": "Completed",
        "notes": "Take after breakfast with a glass of water.",
    },
    {
        "day_offset": 0,
        "type": "appointment",
        "title": "Follow-up consultation",
        "category": "Follow-up",
        "start": "10:30",
        "end": "11:15",
        "provider": "Dr. Aarav Shrestha",
        "location": "Patan Hospital, Lalitpur",
        "reminder": "1 hour before",
        "status": "Confirmed",
        "notes": "Bring your recent reports, blood pressure log and current medicine list.",
    },
    {
        "day_offset": 3,
        "type": "appointment",
        "title": "Cardiology OPD consultation",
        "category": "Consultation",
        "start": "10:30",
        "end": "11:15",
        "provider": "Dr. Sunita Maharjan",
        "location": "Shahid Gangalal National Heart Centre, Bansbari",
        "reminder": "1 hour before",
        "status": "Confirmed",
        "notes": "Discuss occasional palpitations and review the latest lipid profile.",
    },
    {
        "day_offset": 4,
        "type": "reminder",
        "title": "Take Metformin 500 mg",
        "category": "Medicine",
        "start": "08:00",
        "end": "08:15",
        "provider": "Self-administered",
        "location": "Home",
        "reminder": "At time",
        "status": "Active",
        "notes": "Take with breakfast. Do not skip the evening dose.",
    },
    {
        "day_offset": 6,
        "type": "appointment",
        "title": "Physiotherapy session",
        "category": "Therapy",
        "start": "16:00",
        "end": "16:45",
        "provider": "Dr. Nisha Karki",
        "location": "Kathmandu Physio Clinic, Lazimpat",
        "reminder": "30 minutes before",
        "status": "Confirmed",
        "notes": "Lower-back mobility session. Wear comfortable clothing and arrive 10 minutes early.",
    },
    {
        "day_offset": 8,
        "type": "reminder",
        "title": "Refill blood pressure prescription",
        "category": "Refill",
        "start": "18:00",
        "end": "18:20",
        "provider": "MediLink Pharmacy",
        "location": "New Baneshwor, Kathmandu",
        "reminder": "1 day before",
        "status": "Pending",
        "notes": "Request a 30-day refill of Amlodipine 5 mg. Carry your prescription record.",
    },
]


MEDICINE_REMINDER_SAMPLES = [
    ("Metformin", "500 mg", "08:00", "After breakfast"),
    ("Amlodipine", "5 mg", "09:00", "After breakfast"),
    ("Metformin", "500 mg", "13:30", "After lunch"),
    ("Atorvastatin", "10 mg", "21:00", "Before bed"),
]

VERIFIED_DATE = "2026-12-16"

TRAUMA_HOSPITALS = [
    {
        "name": "National Trauma Center",
        "facility_type": "hospital",
        "address": "Mahankal, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-5326863",
        "specialty": "Dedicated trauma center with emergency, neurosurgery, orthopedics & critical care",
        "latitude": 27.7042973,
        "longitude": 85.3133088,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "dedicated_trauma_center",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://nationaltraumacenter.gov.np/en/contact",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Tribhuvan University Teaching Hospital (TUTH)",
        "facility_type": "hospital",
        "address": "Maharajgunj, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-4512505",
        "specialty": "Tertiary referral teaching hospital with 24/7 emergency medicine, orthopedics & trauma surgery, neurosurgery",
        "latitude": 27.7349995,
        "longitude": 85.3309597,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "specialized_trauma_services",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://tuth.org.np/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Bir Hospital",
        "facility_type": "hospital",
        "address": "Mahaboudha, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-5321119",
        "specialty": "Tertiary public hospital with 24/7 emergency services & specialist care",
        "latitude": 27.7056125,
        "longitude": 85.3137698,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "general_emergency_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://www.birhospital.gov.np/en/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Grande International Hospital",
        "facility_type": "hospital",
        "address": "Dhapasi, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-5159266",
        "specialty": "24/7 emergency with stand-by trauma team & critical care",
        "latitude": 27.752876,
        "longitude": 85.325889,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "specialized_trauma_services",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://www.grandehospital.com/en/contact-us",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "HAMS Hospital",
        "facility_type": "hospital",
        "address": "Mandikhatar Road, Dhumbarahi, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-4377404",
        "specialty": "24/7 emergency & ambulance, orthopedics & trauma, neurosurgery",
        "latitude": 27.7333877,
        "longitude": 85.3463387,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "specialized_trauma_services",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://hamshospital.com/contact/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Nepal Orthopaedic Hospital",
        "facility_type": "hospital",
        "address": "Gokarneshwor-06, Jorpati, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-4911725",
        "specialty": "Orthopedic trauma, bone & joint emergency care",
        "latitude": 27.720166,
        "longitude": 85.381191,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "orthopedic_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://noh.com.np/services/emergency-services",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Civil Service Hospital of Nepal",
        "facility_type": "hospital",
        "address": "Min Bhawan, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-4107000",
        "specialty": "Government hospital with 24/7 emergency services & specialist care",
        "latitude": 27.6863031,
        "longitude": 85.3388038,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "general_emergency_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "partially_verified",
        "source_url": "https://csh.gov.np/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Norvic International Hospital",
        "facility_type": "hospital",
        "address": "Thapathali, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-5970032",
        "specialty": "Multi-specialty hospital with 24/7 emergency services",
        "latitude": 27.68994,
        "longitude": 85.3189355,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "general_emergency_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://www.norvichospital.com/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Kathmandu Medical College Teaching Hospital",
        "facility_type": "hospital",
        "address": "Sinamangal, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-4576152",
        "specialty": "Teaching hospital with 24x7 emergency services",
        "latitude": 27.6958593,
        "longitude": 85.3533626,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "general_emergency_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://kmc.edu.np/contact/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Shree Birendra Hospital",
        "facility_type": "hospital",
        "address": "Chhauni, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-5371940",
        "specialty": "Army tertiary referral hospital with 24/7 accident & emergency, surgery & orthopedics",
        "latitude": 27.7112877,
        "longitude": 85.2912673,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "specialized_trauma_services",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://birendrahospital.nepalarmy.mil.np/page/emergency",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Nepal National Hospital",
        "facility_type": "hospital",
        "address": "Kalanki, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-5225101",
        "specialty": "24/7 emergency, modular ICU/OT, orthopedics & general surgery",
        "latitude": 27.6946762,
        "longitude": 85.2819814,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "general_emergency_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://nepalnationalhospital.com.np/contact/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Sushma Koirala Memorial Hospital",
        "facility_type": "hospital",
        "address": "Salambutar, Shankharapur, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-4450826",
        "specialty": "Specialized burn, plastic & reconstructive trauma surgery",
        "latitude": 27.7238475,
        "longitude": 85.4532245,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "burn_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://skmh.org.np/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Patan Hospital",
        "facility_type": "hospital",
        "address": "Lagankhel, Lalitpur",
        "city": "Lalitpur",
        "phone": "+977-01-5422278",
        "specialty": "Academic hospital with emergency medicine & orthopedic surgery/trauma department",
        "latitude": 27.668302,
        "longitude": 85.3205683,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "specialized_trauma_services",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://web.pahs.edu.np/contact-us/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "B&B Hospital",
        "facility_type": "hospital",
        "address": "Gwarko, Lalitpur",
        "city": "Lalitpur",
        "phone": "+977-01-5970999",
        "specialty": "Emergency & trauma care, critical care & surgical services",
        "latitude": 27.6651235,
        "longitude": 85.3295918,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "specialized_trauma_services",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://www.bbhospital.com.np/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Nepal Mediciti Hospital",
        "facility_type": "hospital",
        "address": "Bhaisepati, Lalitpur",
        "city": "Lalitpur",
        "phone": "+977-01-4217766",
        "specialty": "Tertiary multi-specialty hospital with 24/7 emergency, ICU & air/ground ambulance",
        "latitude": 27.6619586,
        "longitude": 85.3026612,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "general_emergency_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://www.nepalmediciti.com/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "KIST Medical College Teaching Hospital",
        "facility_type": "hospital",
        "address": "Mahalaxmi Municipality, Ward No. 1, Lalitpur",
        "city": "Lalitpur",
        "phone": "+977-01-5201496",
        "specialty": "Teaching hospital with 24/7 emergency services",
        "latitude": 27.6628241,
        "longitude": 85.3347172,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "general_emergency_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://www.kistmcth.edu.np/contact-us",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Alka Hospital",
        "facility_type": "hospital",
        "address": "Jawalakhel, Lalitpur",
        "city": "Lalitpur",
        "phone": "+977-01-5970795",
        "specialty": "24/7 emergency, ICU, neurosurgery & orthopedics",
        "latitude": 27.674594,
        "longitude": 85.315102,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "general_emergency_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://www.alkahospital.com/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Star Hospital",
        "facility_type": "hospital",
        "address": "Sanepa Height-2, Ring Road, Lalitpur",
        "city": "Lalitpur",
        "phone": "+977-01-5450198",
        "specialty": "100-bed multi-specialty hospital with 24/7 emergency services & ambulance",
        "latitude": 27.6811965,
        "longitude": 85.3028007,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "general_emergency_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://www.starhospitallimited.com/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Bhaktapur Hospital",
        "facility_type": "hospital",
        "address": "Dudhpati, Bhaktapur",
        "city": "Bhaktapur",
        "phone": "+977-01-6610798",
        "specialty": "Government hospital with 24-hour emergency, laboratory & pharmacy services",
        "latitude": 27.6719188,
        "longitude": 85.4220317,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "general_emergency_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "partially_verified",
        "source_url": "https://www.bhaktapurhospital.gov.np/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Madhyapur Hospital",
        "facility_type": "hospital",
        "address": "Madhyapur Thimi, Bhaktapur",
        "city": "Bhaktapur",
        "phone": "+977-01-5093372",
        "specialty": "24/7 emergency, ICU, neurosurgery & orthopedics",
        "latitude": 27.6723706,
        "longitude": 85.3879631,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "general_emergency_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://madhyapurhospital.com.np/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Dr. Iwamura Memorial Hospital",
        "facility_type": "hospital",
        "address": "Sallaghari, Bhaktapur",
        "city": "Bhaktapur",
        "phone": "+977-01-6612695",
        "specialty": "24/7 emergency & ambulance, orthopedic trauma & joint reconstruction, ICU/CCU",
        "latitude": 27.6725807,
        "longitude": 85.4119034,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "orthopedic_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://www.iwamurahospital.com/contact-us/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Nepal Korea Friendship Municipality Hospital",
        "facility_type": "hospital",
        "address": "Madhyapur Thimi-5, Bhaktapur",
        "city": "Bhaktapur",
        "phone": "+977-01-6633442",
        "specialty": "Municipal hospital with 24/7 emergency, emergency orthopedic & general surgery, ICU",
        "latitude": 27.6786129,
        "longitude": 85.3837607,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "general_emergency_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://nkfmh.org.np/services/24-hours-services/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "KMC Hospital - Duwakot",
        "facility_type": "hospital",
        "address": "Duwakot, Changunarayan, Bhaktapur",
        "city": "Bhaktapur",
        "phone": "+977-01-6618007",
        "specialty": "KMC hospital campus with 24-hour emergency services",
        "latitude": 27.6842668,
        "longitude": 85.4110059,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "general_emergency_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "partially_verified",
        "source_url": "https://www.bhaktapur.com/directory/kmc-hospital/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Khwopa Hospital",
        "facility_type": "hospital",
        "address": "Chyamasingh-9, Bhaktapur",
        "city": "Bhaktapur",
        "phone": "+977-01-6610317",
        "specialty": "Municipal hospital with 24/7 emergency casualty care",
        "latitude": 27.673737,
        "longitude": 85.438984,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "general_emergency_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "partially_verified",
        "source_url": "https://www.bhaktapur.com/directory/khwopa-hospital/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Kirtipur Hospital",
        "facility_type": "hospital",
        "address": "Kirtipur Ward No. 2, Dev Dhoka, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-4331390",
        "specialty": "24/7 emergency, burn care & plastic surgery; national burn referral center",
        "latitude": 27.6825156,
        "longitude": 85.273287,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "burn_trauma",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://kirtipurhospital.org.np/contact",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Bhaktapur International Hospital",
        "facility_type": "hospital",
        "address": "Kaushaltar, Bhaktapur",
        "city": "Bhaktapur",
        "phone": "+977-01-6637171",
        "specialty": "24/7 emergency, orthopedics & trauma care, multi-specialty services",
        "latitude": 27.6746139,
        "longitude": 85.3664214,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "specialized_trauma_services",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://bhaktapurinternationalhospital.com/",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Lalitpur Metro City Hospital",
        "facility_type": "hospital",
        "address": "Kusunti Height, Damodar Marg, Lalitpur",
        "city": "Lalitpur",
        "phone": "+977-01-5407172",
        "specialty": "24/7 emergency & trauma, ICU, surgery (OT) & orthopedics",
        "latitude": 27.6634769,
        "longitude": 85.3147745,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "specialized_trauma_services",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://lmch.com.np/contact",
        "last_verified": VERIFIED_DATE,
    },
    {
        "name": "Nepal Police Hospital",
        "facility_type": "hospital",
        "address": "Maharajgunj, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-5971940",
        "specialty": "24-hour emergency with triage & trauma care, orthopedics & traumatology, surgery",
        "latitude": 27.7307478,
        "longitude": 85.3231066,
        "hours_badge": "Open 24 hours",
        "trauma_capability": "specialized_trauma_services",
        "emergency_available": True,
        "emergency_24_7": True,
        "verification_status": "verified",
        "source_url": "https://nph.nepalpolice.gov.np/departments/emergency/",
        "last_verified": VERIFIED_DATE,
    },
]

LEGACY_TRAUMA_CENTER_NAMES = (
    "National Trauma Center",
    "Kirtipur Hospital Trauma Unit",
    "Bir Hospital Trauma Unit",
    "TU Teaching Hospital Emergency",
    "Patan Hospital Emergency",
    "Civil Service Hospital",
    "Bhaktapur Hospital",
    "Nepal Medical College",
    "KIST Medical College",
    "Dhulikhel Hospital",
    "Nepal Army Hospital",
    "Police Hospital",
)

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
    ("Sildenafil", "Nitroglycerin", "high", "Taking sildenafil with nitrates such as nitroglycerin can cause a dangerous drop in blood pressure."),
    ("Tadalafil", "Nitroglycerin", "high", "Combining tadalafil with nitrates can cause a severe drop in blood pressure."),
    ("Warfarin", "Fluconazole", "high", "Fluconazole can increase warfarin levels and the risk of serious bleeding."),
    ("Warfarin", "Amiodarone", "high", "Amiodarone can increase warfarin levels and the risk of bleeding."),
    ("Warfarin", "Amoxicillin", "moderate", "Antibiotics like amoxicillin can increase the effect of warfarin; INR monitoring may be needed."),
    ("Warfarin", "Erythromycin", "high", "Erythromycin can increase warfarin levels and the risk of bleeding."),
    ("Clarithromycin", "Warfarin", "high", "Clarithromycin can increase warfarin levels and the risk of bleeding."),
    ("Sertraline", "Warfarin", "high", "Sertraline can increase the bleeding risk when taken with warfarin."),
    ("Aspirin", "Clopidogrel", "moderate", "Using aspirin with clopidogrel increases the risk of bleeding."),
    ("Ibuprofen", "Lisinopril", "moderate", "NSAIDs like ibuprofen may reduce the blood pressure effect of lisinopril and strain the kidneys."),
    ("Ibuprofen", "Losartan", "moderate", "NSAIDs like ibuprofen may reduce the blood pressure effect of losartan and strain the kidneys."),
    ("Ibuprofen", "Furosemide", "moderate", "Ibuprofen may reduce the diuretic effect of furosemide and increase the risk of kidney problems."),
    ("Naproxen", "Lisinopril", "moderate", "Naproxen may reduce the blood pressure effect of lisinopril and strain the kidneys."),
    ("Metformin", "Alcohol", "moderate", "Drinking alcohol while taking metformin raises the risk of low blood sugar and lactic acidosis."),
    ("Metronidazole", "Alcohol", "moderate", "Drinking alcohol with metronidazole can cause nausea, flushing and a rapid heartbeat."),
    ("Ciprofloxacin", "Theophylline", "high", "Ciprofloxacin can raise theophylline levels and cause serious heart or seizure side effects."),
    ("Clarithromycin", "Digoxin", "high", "Clarithromycin can raise digoxin levels and cause heart rhythm problems."),
    ("Amiodarone", "Simvastatin", "high", "Amiodarone can raise simvastatin levels and increase the risk of severe muscle injury."),
    ("Sertraline", "Ibuprofen", "moderate", "SSRIs like sertraline with NSAIDs like ibuprofen increase the risk of stomach bleeding."),
    ("Fluoxetine", "Ibuprofen", "moderate", "SSRIs like fluoxetine with NSAIDs like ibuprofen increase the risk of stomach bleeding."),
    ("Tramadol", "Amitriptyline", "moderate", "Combining tramadol with amitriptyline can raise the risk of serotonin syndrome and seizures."),
    ("Sertraline", "Amitriptyline", "moderate", "Combining two serotonergic antidepressants can raise the risk of serotonin syndrome."),
    ("Losartan", "Potassium Chloride", "high", "Losartan with potassium supplements can cause dangerously high potassium levels."),
    ("Lisinopril", "Ramipril", "high", "Combining two ACE inhibitors increases the risk of low blood pressure, kidney problems and high potassium."),
    ("Losartan", "Ramipril", "high", "Combining an ARB with an ACE inhibitor increases the risk of low blood pressure, kidney problems and high potassium."),
    ("Enalapril", "Spironolactone", "high", "Combining enalapril with spironolactone can cause dangerously high potassium levels."),
    ("Enalapril", "Potassium Chloride", "high", "Enalapril with potassium supplements can cause dangerously high potassium levels."),
    ("Enalapril", "Losartan", "high", "Combining an ACE inhibitor with an ARB increases the risk of low blood pressure, kidney problems and high potassium."),
    ("Ramipril", "Spironolactone", "high", "Combining ramipril with spironolactone can cause dangerously high potassium levels."),
    ("Ramipril", "Potassium Chloride", "high", "Ramipril with potassium supplements can cause dangerously high potassium levels."),
    ("Spironolactone", "Potassium Chloride", "high", "Spironolactone with potassium supplements can cause dangerously high potassium levels."),
    ("Metoprolol", "Verapamil", "moderate", "Metoprolol with verapamil can slow the heart rate and lower blood pressure too much."),
    ("Atenolol", "Verapamil", "moderate", "Atenolol with verapamil can slow the heart rate and lower blood pressure too much."),
    ("Digoxin", "Verapamil", "moderate", "Verapamil can raise digoxin levels; digoxin levels may need monitoring."),
    ("Levothyroxine", "Ferrous Sulfate", "moderate", "Iron supplements can reduce how well levothyroxine is absorbed; separate doses by several hours."),
    ("Levothyroxine", "Omeprazole", "moderate", "Omeprazole may reduce levothyroxine absorption; your doctor may monitor thyroid levels."),
    ("Clopidogrel", "Esomeprazole", "moderate", "Esomeprazole may reduce clopidogrel's ability to prevent blood clots."),
    ("Prednisolone", "Ibuprofen", "moderate", "Corticosteroids like prednisolone with NSAIDs like ibuprofen increase the risk of stomach bleeding."),
    ("Prednisolone", "Aspirin", "moderate", "Corticosteroids like prednisolone with aspirin increase the risk of stomach bleeding."),
    ("Methotrexate", "Ibuprofen", "high", "NSAIDs like ibuprofen can reduce methotrexate clearance and increase toxic side effects."),
    ("Methotrexate", "Aspirin", "high", "Aspirin can reduce methotrexate clearance and increase toxic side effects."),
    ("Lithium", "Ibuprofen", "high", "NSAIDs like ibuprofen can raise lithium levels and cause toxicity."),
    ("Simvastatin", "Erythromycin", "high", "Erythromycin can raise simvastatin levels and increase the risk of severe muscle injury."),
    ("Atorvastatin", "Erythromycin", "high", "Erythromycin can raise atorvastatin levels and increase the risk of muscle injury."),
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
    ("Bir Hospital", "Mahaboudha, Kathmandu 44600", "Kathmandu", "+977-01-5321119", 27.7056125, 85.3137698),
    ("Teaching Hospital, Maharajgunj", "Maharajgunj, Kathmandu 44600", "Kathmandu", "+977-1-4412303", 27.744000, 85.330000),
    ("Patan Academy of Health Sciences", "Lagankhel, Lalitpur 44700", "Lalitpur", "+977-1-5522295", 27.668100, 85.320600),
    ("KIST Medical College", "Gwarko, Lalitpur 44700", "Lalitpur", "+977-1-5201680", 27.667000, 85.332000),
    ("Civil Service Hospital", "Minbhawan, Kathmandu 44600", "Kathmandu", "+977-1-4107000", 27.686000, 85.339000),
    ("B&B Hospital", "Gwarko, Lalitpur 44700", "Lalitpur", "+977-1-5006107", 27.665000, 85.334000),
]

# Local copies of real hospital photos sourced from official hospital sites
# and Wikimedia Commons.
HOSPITAL_PHOTOS = {
    "Norvic International Hospital": "images/hospitals/norvic-international-hospital.jpg",
    "Grande International Hospital": "images/hospitals/grande-international-hospital.jpg",
    "Bir Hospital": "images/hospitals/bir-hospital.jpg",
    "Teaching Hospital, Maharajgunj": "images/hospitals/teaching-hospital-maharajgunj.jpg",
    "Patan Academy of Health Sciences": "images/hospitals/patan-academy-health-sciences.jpg",
    "KIST Medical College": "images/hospitals/kist-medical-college.jpg",
    "Civil Service Hospital": "images/hospitals/civil-service-hospital.jpg",
    "B&B Hospital": "images/hospitals/bb-hospital.jpg",
    "Kathmandu Model Hospital": "images/hospitals/kathmandu-model-hospital.jpg",
    "Om Hospital & Research Centre": "images/hospitals/om-hospital.jpg",
    "Vayodha Hospital": "images/hospitals/vayodha-hospital.jpg",
    "Sukraraj Tropical & Infectious Disease Hospital": "images/hospitals/sukraraj-hospital.jpg",
    "Paropakar Maternity & Women's Hospital": "images/hospitals/paropakar-hospital.jpg",
    "Nepal Cancer Hospital & Research Centre": "images/hospitals/nepal-cancer-hospital.jpg",
    "Bhaktapur Cancer Hospital": "images/hospitals/bhaktapur-cancer-hospital.jpg",
    "Siddhi Memorial Hospital": "images/hospitals/siddhi-memorial-hospital.jpg",
    "Kanti Children's Hospital": "images/hospitals/kanti-childrens-hospital.jpg",
    "Shahid Gangalal National Heart Centre": "images/hospitals/shahid-gangalal-heart-centre.jpg",
}

HOSPITAL_PHOTO_ALIASES = {
    "Tribhuvan University Teaching Hospital (TUTH)": "Teaching Hospital, Maharajgunj",
    "Patan Hospital": "Patan Academy of Health Sciences",
    "KIST Medical College Teaching Hospital": "KIST Medical College",
    "Civil Service Hospital of Nepal": "Civil Service Hospital",
}


def hospital_photo(name):
    target = HOSPITAL_PHOTO_ALIASES.get(name, name)
    return HOSPITAL_PHOTOS.get(target)

HOSPITAL_PROFILES = {
    "Norvic International Hospital": {
        "overview": (
            "Norvic International Hospital is a multi-specialty private hospital "
            "in Thapathali, Kathmandu, providing 24-hour emergency care, specialist "
            "outpatient clinics, diagnostic services and inpatient treatment."
        ),
        "emergency_phone": "+977-1-5970032",
        "hours_badge": "Open 24 hours",
        "opd_hours": "Sun–Fri, 8:00 AM–6:00 PM",
        "er_hours": "Open 24 hours",
        "entrance": "Emergency entrance accessible from the main hospital driveway.",
        "tags": "Cardiology · Neurology · Emergency · Diagnostics",
        "services": [
            "Cardiology",
            "Neurology",
            "Dermatology",
            "Emergency",
            "Diagnostics",
            "Pharmacy",
        ],
        "departments": [
            {
                "name": "Cardiology",
                "tags": "Heart care · Outpatient consultation",
                "doctor": "Dr. Aarav Shrestha",
                "role": "Consultant Cardiologist",
            },
            {
                "name": "Neurology",
                "tags": "Brain & nerve care · Outpatient consultation",
                "doctor": "Dr. Rajeshwari Thapa",
                "role": "Consultant Neurologist",
            },
            {
                "name": "Dermatology",
                "tags": "Skin care · Outpatient consultation",
                "doctor": "Dr. Dipak Raj Pandey",
                "role": "Consultant Dermatologist",
            },
            {
                "name": "Emergency & Critical Care",
                "tags": "24/7 triage · Urgent care",
                "doctor": "Duty Medical Officer",
                "role": "Emergency Department",
            },
        ],
        "facilities": [
            {
                "name": "24/7 Emergency",
                "desc": "Rapid triage, resuscitation and urgent stabilization",
            },
            {
                "name": "Diagnostic Lab & Imaging",
                "desc": "On-site pathology, ultrasound, X-ray and CT services",
            },
            {
                "name": "Operating Theatres",
                "desc": "Surgical suites with critical-care support",
            },
            {
                "name": "Pharmacy",
                "desc": "Inpatient and outpatient prescription medicines",
            },
        ],
    },
    "Grande International Hospital": {
        "overview": (
            "Grande International Hospital is a multi-specialty private hospital "
            "in Dhapasi, Kathmandu, offering emergency care, specialist outpatient "
            "clinics, diagnostics, surgery and inpatient services."
        ),
        "emergency_phone": "+977-1-5159266",
        "hours_badge": "Open 24 hours",
        "opd_hours": "Sun–Fri, 8:00 AM–6:00 PM",
        "er_hours": "Open 24 hours",
        "entrance": "Use the main hospital entrance; emergency access is signposted.",
        "tags": "Cardiology · Dermatology · ENT · Emergency",
        "services": [
            "Cardiology",
            "Dermatology",
            "ENT",
            "Emergency",
            "Diagnostics",
            "Pharmacy",
        ],
        "departments": [
            {
                "name": "Cardiology",
                "tags": "Heart care · Outpatient consultation",
                "doctor": "Dr. Binita Gurung",
                "role": "Consultant Cardiologist",
            },
            {
                "name": "Dermatology",
                "tags": "Skin care · Outpatient consultation",
                "doctor": "Dr. Roshani Shakya",
                "role": "Consultant Dermatologist",
            },
            {
                "name": "ENT",
                "tags": "Ear, nose & throat care · Outpatient consultation",
                "doctor": "Dr. Nisha Gurung",
                "role": "Consultant ENT Specialist",
            },
            {
                "name": "Emergency & Critical Care",
                "tags": "24/7 triage · Urgent care",
                "doctor": "Duty Medical Officer",
                "role": "Emergency Department",
            },
        ],
        "facilities": [
            {
                "name": "24/7 Emergency",
                "desc": "Urgent assessment and stabilization",
            },
            {
                "name": "Diagnostic Imaging",
                "desc": "X-ray, ultrasound, CT and MRI support",
            },
            {
                "name": "Operating Theatres",
                "desc": "Modern surgical suites and recovery care",
            },
            {
                "name": "Pharmacy",
                "desc": "Prescription medicines and discharge counselling",
            },
        ],
    },
    "Bir Hospital": {
        "overview": (
            "Bir Hospital is a major government hospital in Mahaboudha, Kathmandu, "
            "offering emergency care, general medicine, specialist outpatient clinics "
            "and inpatient treatment for patients from across Nepal."
        ),
        "emergency_phone": "+977-01-5321119",
        "hours_badge": "Open 24 hours",
        "opd_hours": "Sun–Fri, 8:00 AM–4:00 PM",
        "er_hours": "Open 24 hours",
        "entrance": "Emergency services are accessed through the main hospital gate.",
        "tags": "Emergency · General Medicine · Cardiology · Neurology",
        "services": [
            "Emergency",
            "General Medicine",
            "Cardiology",
            "Neurology",
            "Diagnostics",
            "Pharmacy",
        ],
        "departments": [
            {
                "name": "Cardiology",
                "tags": "Heart care · Outpatient consultation",
                "doctor": "Dr. Prakash Adhikari",
                "role": "Consultant Cardiologist",
            },
            {
                "name": "Neurology",
                "tags": "Brain & nerve care · Outpatient consultation",
                "doctor": "Dr. Bikram Karki",
                "role": "Consultant Neurologist",
            },
            {
                "name": "General Medicine",
                "tags": "Internal medicine · Outpatient consultation",
                "doctor": "Dr. Gaurav Adhikari",
                "role": "Consultant Physician",
            },
            {
                "name": "Emergency",
                "tags": "24/7 triage · Acute care",
                "doctor": "Duty Medical Officer",
                "role": "Emergency Department",
            },
        ],
        "facilities": [
            {
                "name": "24/7 Emergency",
                "desc": "Round-the-clock emergency assessment and care",
            },
            {
                "name": "Diagnostic Lab & Imaging",
                "desc": "Pathology, X-ray, ultrasound and CT services",
            },
            {
                "name": "Inpatient Wards",
                "desc": "General and specialist inpatient care",
            },
            {
                "name": "Pharmacy",
                "desc": "Hospital pharmacy for inpatient and outpatient medicines",
            },
        ],
    },
    "Teaching Hospital, Maharajgunj": {
        "overview": (
            "Teaching Hospital, Maharajgunj is a tertiary teaching hospital offering "
            "specialist outpatient clinics, emergency care, diagnostic services and "
            "inpatient treatment alongside medical education."
        ),
        "emergency_phone": "+977-1-4412303",
        "hours_badge": "Open 24 hours",
        "opd_hours": "Sun–Fri, 8:00 AM–5:00 PM",
        "er_hours": "Open 24 hours",
        "entrance": "Follow signs to the emergency department near the main entrance.",
        "tags": "Cardiology · Neurology · Orthopedics · Emergency",
        "services": [
            "Cardiology",
            "Neurology",
            "Orthopedics",
            "Emergency",
            "Diagnostics",
            "Pharmacy",
        ],
        "departments": [
            {
                "name": "Cardiology",
                "tags": "Heart care · Outpatient consultation",
                "doctor": "Dr. Sunita Maharjan",
                "role": "Consultant Cardiologist",
            },
            {
                "name": "Neurology",
                "tags": "Brain & nerve care · Outpatient consultation",
                "doctor": "Dr. Eshan Maharjan",
                "role": "Consultant Neurologist",
            },
            {
                "name": "Orthopedics",
                "tags": "Bone & joint care · Outpatient consultation",
                "doctor": "Dr. Kabita Gurung",
                "role": "Consultant Orthopedic Surgeon",
            },
            {
                "name": "Emergency",
                "tags": "24/7 triage · Acute care",
                "doctor": "Duty Medical Officer",
                "role": "Emergency Department",
            },
        ],
        "facilities": [
            {
                "name": "24/7 Emergency",
                "desc": "Emergency assessment, resuscitation and referral",
            },
            {
                "name": "Operating Theatres",
                "desc": "Surgical suites for emergency and planned procedures",
            },
            {
                "name": "Intensive Care Unit",
                "desc": "Critical-care monitoring and support",
            },
            {
                "name": "Diagnostic Lab & Imaging",
                "desc": "On-site laboratory, X-ray, ultrasound and CT services",
            },
        ],
    },
    "Patan Academy of Health Sciences": {
        "overview": (
            "Patan Academy of Health Sciences is a tertiary teaching hospital in "
            "Lagankhel, Lalitpur, providing specialist outpatient care, emergency "
            "services, diagnostics and inpatient treatment."
        ),
        "emergency_phone": "+977-1-5522295",
        "hours_badge": "Open 24 hours",
        "opd_hours": "Sun–Fri, 8:00 AM–5:00 PM",
        "er_hours": "Open 24 hours",
        "entrance": "Emergency access is marked near the main hospital entrance.",
        "tags": "Pediatrics · Orthopedics · General Medicine · Emergency",
        "services": [
            "Pediatrics",
            "Orthopedics",
            "General Medicine",
            "Emergency",
            "Diagnostics",
            "Pharmacy",
        ],
        "departments": [
            {
                "name": "Pediatrics",
                "tags": "Child health · Outpatient consultation",
                "doctor": "Dr. Deepika Rai",
                "role": "Consultant Pediatrician",
            },
            {
                "name": "Orthopedics",
                "tags": "Bone & joint care · Outpatient consultation",
                "doctor": "Dr. Santosh Yadav",
                "role": "Consultant Orthopedic Surgeon",
            },
            {
                "name": "General Medicine",
                "tags": "Internal medicine · Outpatient consultation",
                "doctor": "Dr. Mohan Prasad Sharma",
                "role": "Consultant Physician",
            },
            {
                "name": "Emergency",
                "tags": "24/7 triage · Acute care",
                "doctor": "Duty Medical Officer",
                "role": "Emergency Department",
            },
        ],
        "facilities": [
            {
                "name": "24/7 Emergency",
                "desc": "Urgent assessment and stabilization",
            },
            {
                "name": "Diagnostic Lab & Imaging",
                "desc": "Pathology and imaging support for outpatients and inpatients",
            },
            {
                "name": "Operating Theatres",
                "desc": "Surgical suites for planned and emergency procedures",
            },
            {
                "name": "Pharmacy",
                "desc": "Hospital pharmacy for prescriptions and inpatient needs",
            },
        ],
    },
    "KIST Medical College": {
        "overview": (
            "KIST Medical College and Teaching Hospital is a multi-specialty teaching "
            "hospital in Gwarko, Lalitpur, offering outpatient clinics, emergency care, "
            "diagnostics and inpatient services."
        ),
        "emergency_phone": "+977-1-5201680",
        "hours_badge": "Open 24 hours",
        "opd_hours": "Sun–Fri, 8:00 AM–5:00 PM",
        "er_hours": "Open 24 hours",
        "entrance": "Emergency department is accessible from the hospital front gate.",
        "tags": "Pediatrics · General Medicine · ENT · Emergency",
        "services": [
            "Pediatrics",
            "General Medicine",
            "ENT",
            "Emergency",
            "Diagnostics",
            "Pharmacy",
        ],
        "departments": [
            {
                "name": "Pediatrics",
                "tags": "Child health · Outpatient consultation",
                "doctor": "Dr. Suman Bhattarai",
                "role": "Consultant Pediatrician",
            },
            {
                "name": "General Medicine",
                "tags": "Internal medicine · Outpatient consultation",
                "doctor": "Dr. Laxmi Tamang",
                "role": "Consultant Physician",
            },
            {
                "name": "ENT",
                "tags": "Ear, nose & throat care · Outpatient consultation",
                "doctor": "Dr. Ishwar Prasad Yadav",
                "role": "Consultant ENT Specialist",
            },
            {
                "name": "Emergency",
                "tags": "24/7 triage · Acute care",
                "doctor": "Duty Medical Officer",
                "role": "Emergency Department",
            },
        ],
        "facilities": [
            {
                "name": "24/7 Emergency",
                "desc": "Round-the-clock emergency assessment and care",
            },
            {
                "name": "Diagnostic Lab & Imaging",
                "desc": "On-site laboratory and imaging services",
            },
            {
                "name": "Operating Theatres",
                "desc": "Surgical suites with recovery area",
            },
            {
                "name": "Pharmacy",
                "desc": "Prescription medicines and medication guidance",
            },
        ],
    },
    "Civil Service Hospital": {
        "overview": (
            "Civil Service Hospital is a government hospital in Minbhawan, Kathmandu, "
            "offering multi-specialty outpatient clinics, emergency care, diagnostics "
            "and inpatient services for civil servants and the public."
        ),
        "emergency_phone": "+977-1-4107000",
        "hours_badge": "Open 24 hours",
        "opd_hours": "Sun–Fri, 8:00 AM–5:00 PM",
        "er_hours": "Open 24 hours",
        "entrance": "Emergency services are signposted from the main entrance.",
        "tags": "Pediatrics · Dermatology · General Medicine · Emergency",
        "services": [
            "Pediatrics",
            "Dermatology",
            "General Medicine",
            "Emergency",
            "Diagnostics",
            "Pharmacy",
        ],
        "departments": [
            {
                "name": "Pediatrics",
                "tags": "Child health · Outpatient consultation",
                "doctor": "Dr. Anjali Shrestha",
                "role": "Consultant Pediatrician",
            },
            {
                "name": "Dermatology",
                "tags": "Skin care · Outpatient consultation",
                "doctor": "Dr. Shristi Maharjan",
                "role": "Consultant Dermatologist",
            },
            {
                "name": "General Medicine",
                "tags": "Internal medicine · Outpatient consultation",
                "doctor": "Dr. Fabiola Shrestha",
                "role": "Consultant Physician",
            },
            {
                "name": "Emergency",
                "tags": "24/7 triage · Acute care",
                "doctor": "Duty Medical Officer",
                "role": "Emergency Department",
            },
        ],
        "facilities": [
            {
                "name": "24/7 Emergency",
                "desc": "Urgent assessment and stabilization",
            },
            {
                "name": "Diagnostic Lab & Imaging",
                "desc": "Pathology, X-ray and ultrasound services",
            },
            {
                "name": "Inpatient Wards",
                "desc": "General and specialist inpatient care",
            },
            {
                "name": "Pharmacy",
                "desc": "Hospital pharmacy for prescriptions and inpatient needs",
            },
        ],
    },
    "B&B Hospital": {
        "overview": (
            "B&B Hospital is a multi-specialty private hospital in Gwarko, Lalitpur, "
            "known for orthopedic care and offering emergency, surgical, pediatric "
            "and outpatient services."
        ),
        "emergency_phone": "+977-1-5006107",
        "hours_badge": "Open 24 hours",
        "opd_hours": "Sun–Fri, 8:00 AM–5:00 PM",
        "er_hours": "Open 24 hours",
        "entrance": "Emergency and trauma access is available from the main road.",
        "tags": "Orthopedics · Pediatrics · ENT · Emergency",
        "services": [
            "Orthopedics",
            "Pediatrics",
            "ENT",
            "Emergency",
            "Surgery",
            "Diagnostics",
        ],
        "departments": [
            {
                "name": "Orthopedics",
                "tags": "Bone & joint care · Trauma surgery",
                "doctor": "Dr. Chirag Thapa",
                "role": "Consultant Orthopedic Surgeon",
            },
            {
                "name": "Pediatrics",
                "tags": "Child health · Outpatient consultation",
                "doctor": "Dr. Nirmal Tamang",
                "role": "Consultant Pediatrician",
            },
            {
                "name": "ENT",
                "tags": "Ear, nose & throat care · Outpatient consultation",
                "doctor": "Dr. Ramesh Khadka",
                "role": "Consultant ENT Specialist",
            },
            {
                "name": "Emergency & Trauma",
                "tags": "24/7 triage · Injury care",
                "doctor": "Duty Medical Officer",
                "role": "Emergency Department",
            },
        ],
        "facilities": [
            {
                "name": "24/7 Emergency",
                "desc": "Emergency and trauma assessment",
            },
            {
                "name": "Orthopedic Theatres",
                "desc": "Surgical suites for bone and joint procedures",
            },
            {
                "name": "Diagnostic Imaging",
                "desc": "X-ray, ultrasound and CT support",
            },
            {
                "name": "Pharmacy",
                "desc": "Prescription medicines and discharge support",
            },
        ],
    },
}

# Hospitals verified on 2026-12-17 that are not part of the trauma center list.
# These live in the canonical hospitals table and are kept separate from the
# verified pharmacy dataset in Database._seed_hospitals().
DIRECTORY_HOSPITALS = [
    {
        "name": "Kathmandu Model Hospital",
        "facility_type": "hospital",
        "address": "Red Cross Marg, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-01-5340806",
        "overview": (
            "Kathmandu Model Hospital is a community general hospital in central "
            "Kathmandu providing emergency, surgical, maternity and dental services."
        ),
        "specialty": "General & emergency care",
        "latitude": 27.7055,
        "longitude": 85.3168,
        "hours_badge": "Open 24 hours",
        "opd_hours": "Sun–Fri, 8:00 AM–5:00 PM",
        "er_hours": "Open 24 hours",
        "tags": "Emergency · Surgery · Maternity",
        "services": ["Emergency", "Surgery", "Maternity", "Dental"],
        "departments": [
            {
                "name": "Emergency",
                "tags": "24/7 triage · Acute care",
                "doctor": "Duty Medical Officer",
                "role": "Emergency Department",
            },
            {
                "name": "General Surgery",
                "tags": "Outpatient surgery · Post-operative care",
                "doctor": "Consultant Surgeon",
                "role": "Surgery Department",
            },
            {
                "name": "Maternity",
                "tags": "Antenatal care · Delivery",
                "doctor": "Obstetrician on duty",
                "role": "Maternity Unit",
            },
        ],
        "facilities": [
            {
                "name": "24/7 Emergency",
                "desc": "Urgent assessment and stabilization",
            },
            {
                "name": "Operating Theatres",
                "desc": "Surgical suites for planned and emergency procedures",
            },
            {
                "name": "Diagnostic Lab & Imaging",
                "desc": "On-site pathology and imaging services",
            },
            {
                "name": "Pharmacy",
                "desc": "Hospital pharmacy for prescriptions and inpatient needs",
            },
        ],
    },
    {
        "name": "Om Hospital & Research Centre",
        "facility_type": "hospital",
        "address": "Chabahil, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-01-4566178",
        "overview": (
            "Om Hospital & Research Centre is a multi-specialty hospital in Chabahil, "
            "Kathmandu, offering cardiac care, emergency services, orthopedics and "
            "intensive care."
        ),
        "specialty": "Multi-specialty & cardiac care",
        "latitude": 27.7175,
        "longitude": 85.3455,
        "hours_badge": "Open 24 hours",
        "opd_hours": "Sun–Fri, 8:00 AM–5:00 PM",
        "er_hours": "Open 24 hours",
        "tags": "Cardiology · Emergency · ICU",
        "services": ["Cardiology", "Emergency", "Orthopedics", "ICU"],
        "departments": [
            {
                "name": "Cardiology",
                "tags": "Heart care · Cardiac diagnostics",
                "doctor": "Consultant Cardiologist",
                "role": "Cardiology Department",
            },
            {
                "name": "Emergency",
                "tags": "24/7 triage · Acute care",
                "doctor": "Duty Medical Officer",
                "role": "Emergency Department",
            },
            {
                "name": "Orthopedics",
                "tags": "Bone & joint care · Surgery",
                "doctor": "Consultant Orthopedic Surgeon",
                "role": "Orthopedics Department",
            },
        ],
        "facilities": [
            {
                "name": "24/7 Emergency",
                "desc": "Urgent assessment and stabilization",
            },
            {
                "name": "Cardiac Care Unit",
                "desc": "Monitored beds for heart patients",
            },
            {
                "name": "Intensive Care Unit",
                "desc": "Critical-care monitoring and support",
            },
            {
                "name": "Pharmacy",
                "desc": "Hospital pharmacy for prescriptions and inpatient needs",
            },
        ],
    },
    {
        "name": "Vayodha Hospital",
        "facility_type": "hospital",
        "address": "Balkhu, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-01-5385013",
        "overview": (
            "Vayodha Hospital is a multi-specialty hospital in Balkhu, Kathmandu, "
            "providing trauma and emergency care, orthopedics, surgery and intensive care."
        ),
        "specialty": "Multi-specialty & trauma care",
        "latitude": 27.6845,
        "longitude": 85.2982,
        "hours_badge": "Emergency 24h",
        "opd_hours": "Sun–Fri, 8:00 AM–5:00 PM",
        "er_hours": "Open 24 hours",
        "tags": "Emergency · Trauma · Orthopedics",
        "services": ["Emergency", "Trauma", "Orthopedics", "ICU"],
        "departments": [
            {
                "name": "Emergency & Trauma",
                "tags": "24/7 triage · Injury care",
                "doctor": "Duty Medical Officer",
                "role": "Emergency Department",
            },
            {
                "name": "Orthopedics",
                "tags": "Bone & joint care · Trauma surgery",
                "doctor": "Consultant Orthopedic Surgeon",
                "role": "Orthopedics Department",
            },
            {
                "name": "Critical Care",
                "tags": "Intensive monitoring · Post-operative care",
                "doctor": "Critical Care Team",
                "role": "Intensive Care Unit",
            },
        ],
        "facilities": [
            {
                "name": "24/7 Emergency",
                "desc": "Emergency and trauma assessment",
            },
            {
                "name": "Operating Theatres",
                "desc": "Surgical suites for trauma and planned procedures",
            },
            {
                "name": "Intensive Care Unit",
                "desc": "Critical-care monitoring and support",
            },
            {
                "name": "Ambulance Service",
                "desc": "Emergency patient transport where available",
            },
        ],
    },
    {
        "name": "Sukraraj Tropical & Infectious Disease Hospital",
        "facility_type": "hospital",
        "address": "Teku, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-01-5353395",
        "overview": (
            "Sukraraj Tropical & Infectious Disease Hospital in Teku, Kathmandu, "
            "specializes in tropical and infectious disease care, emergency services, "
            "diagnostics and vaccination."
        ),
        "specialty": "Tropical & infectious disease care",
        "latitude": 27.6948,
        "longitude": 85.3062,
        "hours_badge": "OPD Mon–Fri 9:00 AM–5:00 PM · ER 24h",
        "opd_hours": "Mon–Fri, 9:00 AM–5:00 PM",
        "er_hours": "Open 24 hours",
        "tags": "Infectious disease · Emergency · Diagnostics",
        "services": ["Infectious disease", "Emergency", "Diagnostics", "Vaccination"],
        "departments": [
            {
                "name": "Infectious Diseases",
                "tags": "Tropical infections · Outpatient care",
                "doctor": "Consultant Physician",
                "role": "Infectious Disease Department",
            },
            {
                "name": "Emergency",
                "tags": "24/7 triage · Acute care",
                "doctor": "Duty Medical Officer",
                "role": "Emergency Department",
            },
            {
                "name": "Vaccination & Diagnostics",
                "tags": "Vaccines · Laboratory testing",
                "doctor": "Public Health Team",
                "role": "Prevention & Diagnostics",
            },
        ],
        "facilities": [
            {
                "name": "24/7 Emergency",
                "desc": "Urgent assessment and isolation support",
            },
            {
                "name": "Diagnostic Laboratory",
                "desc": "Blood work, microbiology and infectious disease testing",
            },
            {
                "name": "Vaccination Clinic",
                "desc": "Routine and travel vaccinations where available",
            },
            {
                "name": "Pharmacy",
                "desc": "Prescription and inpatient medicines",
            },
        ],
    },
    {
        "name": "Paropakar Maternity & Women's Hospital",
        "facility_type": "hospital",
        "address": "Maternity Hospital Road, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-01-5353276",
        "overview": (
            "Paropakar Maternity & Women's Hospital is a dedicated maternity and "
            "women's health hospital in Kathmandu, offering antenatal care, delivery, "
            "gynecology and neonatal services."
        ),
        "specialty": "Maternity & women's health",
        "latitude": 27.6922,
        "longitude": 85.3168,
        "hours_badge": "Open 24 hours",
        "opd_hours": "Sun–Fri, 8:00 AM–5:00 PM",
        "er_hours": "Open 24 hours",
        "tags": "Maternity · Gynecology · Neonatal care",
        "services": ["Maternity", "Gynecology", "Neonatal care", "Emergency"],
        "departments": [
            {
                "name": "Maternity",
                "tags": "Antenatal care · Labour & delivery",
                "doctor": "Obstetrician on duty",
                "role": "Maternity Department",
            },
            {
                "name": "Gynecology",
                "tags": "Women's health · Outpatient consultation",
                "doctor": "Consultant Gynecologist",
                "role": "Gynecology Department",
            },
            {
                "name": "Neonatal Care",
                "tags": "Newborn care · Special care nursery",
                "doctor": "Pediatrician on duty",
                "role": "Neonatal Unit",
            },
        ],
        "facilities": [
            {
                "name": "Labour & Delivery Rooms",
                "desc": "Maternity rooms with obstetric support",
            },
            {
                "name": "Neonatal Special Care",
                "desc": "Monitoring and care for newborn babies",
            },
            {
                "name": "24/7 Emergency",
                "desc": "Emergency obstetric and gynecologic assessment",
            },
            {
                "name": "Diagnostic Lab & Imaging",
                "desc": "Pregnancy and women's health diagnostics",
            },
        ],
    },
    {
        "name": "Nepal Cancer Hospital & Research Centre",
        "facility_type": "hospital",
        "address": "Harisiddhi, Lalitpur 44700",
        "city": "Lalitpur",
        "phone": "+977-980-3001333",
        "overview": (
            "Nepal Cancer Hospital & Research Centre in Harisiddhi, Lalitpur, provides "
            "specialist cancer care including chemotherapy, radiation therapy, surgery "
            "and palliative support."
        ),
        "specialty": "Cancer specialty hospital",
        "latitude": 27.6362,
        "longitude": 85.3448,
        "hours_badge": "OPD 9:00 AM–5:00 PM · ER 24h",
        "opd_hours": "Daily, 9:00 AM–5:00 PM",
        "er_hours": "Open 24 hours",
        "tags": "Oncology · Radiation therapy · Chemotherapy",
        "services": ["Oncology", "Radiation therapy", "Chemotherapy", "Diagnostics"],
        "departments": [
            {
                "name": "Medical Oncology",
                "tags": "Chemotherapy · Systemic treatment",
                "doctor": "Consultant Oncologist",
                "role": "Medical Oncology",
            },
            {
                "name": "Radiation Oncology",
                "tags": "Radiotherapy planning · Treatment",
                "doctor": "Radiation Oncologist",
                "role": "Radiation Oncology",
            },
            {
                "name": "Surgical Oncology",
                "tags": "Cancer surgery · Post-operative care",
                "doctor": "Consultant Surgical Oncologist",
                "role": "Surgical Oncology",
            },
        ],
        "facilities": [
            {
                "name": "Chemotherapy Day Care",
                "desc": "Monitored day-care treatment spaces",
            },
            {
                "name": "Radiation Therapy",
                "desc": "Specialist radiotherapy planning and treatment",
            },
            {
                "name": "Diagnostic Lab & Imaging",
                "desc": "Pathology and imaging for cancer diagnosis and follow-up",
            },
            {
                "name": "Palliative Care",
                "desc": "Support for pain and symptom management",
            },
        ],
    },
    {
        "name": "Bhaktapur Cancer Hospital",
        "facility_type": "hospital",
        "address": "Dudhpati, Bhaktapur 44800",
        "city": "Bhaktapur",
        "phone": "+977-01-6611532",
        "overview": (
            "Bhaktapur Cancer Hospital provides specialist oncology services in "
            "Dudhpati, Bhaktapur, including chemotherapy, cancer surgery, diagnostics "
            "and palliative care."
        ),
        "specialty": "Cancer specialty hospital",
        "latitude": 27.6731739,
        "longitude": 85.4197464,
        "hours_badge": "OPD Mon–Fri 8:30 AM–4:00 PM · ER 24h",
        "opd_hours": "Mon–Fri, 8:30 AM–4:00 PM",
        "er_hours": "Open 24 hours",
        "tags": "Oncology · Surgery · Chemotherapy",
        "services": ["Oncology", "Surgery", "Chemotherapy", "Palliative care"],
        "departments": [
            {
                "name": "Medical Oncology",
                "tags": "Chemotherapy · Follow-up care",
                "doctor": "Consultant Oncologist",
                "role": "Medical Oncology",
            },
            {
                "name": "Surgical Oncology",
                "tags": "Cancer surgery · Post-operative care",
                "doctor": "Consultant Surgical Oncologist",
                "role": "Surgical Oncology",
            },
            {
                "name": "Palliative Care",
                "tags": "Pain relief · Symptom support",
                "doctor": "Palliative Care Team",
                "role": "Supportive Care",
            },
        ],
        "facilities": [
            {
                "name": "Chemotherapy Unit",
                "desc": "Day-care chemotherapy with clinical monitoring",
            },
            {
                "name": "Operating Theatres",
                "desc": "Surgical suites for oncology procedures",
            },
            {
                "name": "Diagnostic Imaging",
                "desc": "Imaging and laboratory support for treatment planning",
            },
            {
                "name": "Pharmacy",
                "desc": "Oncology and supportive-care medicines",
            },
        ],
    },
    {
        "name": "Siddhi Memorial Hospital",
        "facility_type": "hospital",
        "address": "Bhimsenthan, Adarsha Bus Stop, Bhaktapur 44800",
        "city": "Bhaktapur",
        "phone": "+977-01-5971442",
        "overview": (
            "Siddhi Memorial Hospital is a women's and children's hospital in "
            "Bhaktapur providing maternity, pediatric, general medicine and diagnostic "
            "services."
        ),
        "specialty": "Women's & children's hospital",
        "latitude": 27.6715,
        "longitude": 85.4243,
        "hours_badge": "Open 24 hours",
        "opd_hours": "Sun–Fri, 8:00 AM–4:00 PM",
        "er_hours": "Open 24 hours",
        "tags": "Maternity · Pediatrics · Diagnostics",
        "services": ["Maternity", "Pediatrics", "General medicine", "Diagnostics"],
        "departments": [
            {
                "name": "Maternity",
                "tags": "Antenatal care · Labour & delivery",
                "doctor": "Obstetrician on duty",
                "role": "Maternity Unit",
            },
            {
                "name": "Pediatrics",
                "tags": "Child health · Outpatient care",
                "doctor": "Consultant Pediatrician",
                "role": "Pediatrics Department",
            },
            {
                "name": "General Medicine",
                "tags": "Outpatient consultation · Acute care",
                "doctor": "Medical Officer on duty",
                "role": "General Medicine",
            },
        ],
        "facilities": [
            {
                "name": "Maternity Unit",
                "desc": "Antenatal, delivery and postnatal care",
            },
            {
                "name": "Pediatric Clinic",
                "desc": "Care for infants, children and adolescents",
            },
            {
                "name": "Diagnostic Lab",
                "desc": "Basic pathology and health screening",
            },
            {
                "name": "Pharmacy",
                "desc": "Prescription medicines and inpatient supplies",
            },
        ],
    },
    {
        "name": "Kanti Children's Hospital",
        "facility_type": "hospital",
        "address": "Maharajgunj, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-01-4511550",
        "overview": (
            "Kanti Children's Hospital in Maharajgunj, Kathmandu, is a dedicated "
            "pediatric hospital providing child emergency care, neonatal services, "
            "pediatric surgery and specialist outpatient clinics."
        ),
        "specialty": "Pediatric hospital & child emergency care",
        "latitude": 27.73472,
        "longitude": 85.32861,
        "hours_badge": "OPD 9:00 AM–3:00 PM · ER 24h",
        "opd_hours": "Daily, 9:00 AM–3:00 PM",
        "er_hours": "Open 24 hours",
        "tags": "Pediatrics · Child emergency · Neonatal care",
        "services": ["Pediatrics", "Pediatric emergency", "Neonatal care", "Pediatric surgery", "Diagnostics"],
        "departments": [
            {
                "name": "Pediatrics",
                "tags": "Child health · Outpatient consultation",
                "doctor": "Consultant Pediatrician",
                "role": "Pediatrics Department",
            },
            {
                "name": "Pediatric Emergency",
                "tags": "24/7 triage · Child emergency care",
                "doctor": "Pediatric Emergency Team",
                "role": "Emergency Department",
            },
            {
                "name": "Neonatal Care",
                "tags": "Newborn care · Special care nursery",
                "doctor": "Neonatologist on duty",
                "role": "Neonatal Unit",
            },
            {
                "name": "Pediatric Surgery",
                "tags": "Children's surgery · Post-operative care",
                "doctor": "Consultant Pediatric Surgeon",
                "role": "Surgery Department",
            },
        ],
        "facilities": [
            {
                "name": "Pediatric Emergency",
                "desc": "24-hour emergency care for children",
            },
            {
                "name": "Neonatal Care Unit",
                "desc": "Special care for newborn and premature babies",
            },
            {
                "name": "Pediatric Wards",
                "desc": "Inpatient care for children and adolescents",
            },
            {
                "name": "Diagnostic Lab",
                "desc": "Pediatric pathology and diagnostic testing",
            },
        ],
    },
    {
        "name": "Shahid Gangalal National Heart Centre",
        "facility_type": "hospital",
        "address": "Bansbari, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-01-4371322",
        "overview": (
            "Shahid Gangalal National Heart Centre in Bansbari, Kathmandu, is a "
            "specialist cardiac hospital providing cardiology, cardiac surgery, "
            "intensive care and diagnostic services."
        ),
        "specialty": "Cardiac specialty hospital",
        "latitude": 27.7342,
        "longitude": 85.3338,
        "hours_badge": "OPD Sun–Fri 8:00 AM–5:00 PM · ER 24h",
        "opd_hours": "Sun–Fri, 8:00 AM–5:00 PM",
        "er_hours": "Open 24 hours",
        "tags": "Cardiology · Cardiac surgery · ICU",
        "services": ["Cardiology", "Cardiac surgery", "ICU", "Diagnostics"],
        "departments": [
            {
                "name": "Cardiology",
                "tags": "Heart care · Cardiac diagnostics",
                "doctor": "Consultant Cardiologist",
                "role": "Cardiology Department",
            },
            {
                "name": "Cardiac Surgery",
                "tags": "Heart surgery · Post-operative care",
                "doctor": "Consultant Cardiac Surgeon",
                "role": "Cardiac Surgery",
            },
            {
                "name": "Intensive Care",
                "tags": "Cardiac monitoring · Critical care",
                "doctor": "Critical Care Team",
                "role": "Intensive Care Unit",
            },
        ],
        "facilities": [
            {
                "name": "Cardiac Catheterisation Lab",
                "desc": "Diagnostic and interventional cardiac procedures",
            },
            {
                "name": "Cardiac Operating Theatres",
                "desc": "Surgical suites for heart procedures",
            },
            {
                "name": "Intensive Care Unit",
                "desc": "Dedicated cardiac monitoring and critical care",
            },
            {
                "name": "Cardiac Diagnostics",
                "desc": "ECG, echocardiography and related testing",
            },
        ],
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

SPECIALTIES = (
    "Cardiology",
    "Neurology",
    "Pediatrics",
    "Orthopedics",
    "Dermatology",
    "General Medicine",
    "ENT",
)

SLOT_TIMES = ["09:00 AM", "10:30 AM", "01:30 PM", "03:30 PM"]
SLOT_TYPES = ("In-person OPD", "Online / Virtual Consultation")
SLOT_STATUS_CYCLE = ("available", "available", "booked", "available", "unavailable")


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


def seed_doctors(db=None, verbose=True):
    """Insert or update hospitals, doctors, profile content and upcoming slots."""
    owns_connection = db is None
    if owns_connection:
        db = Database()
    try:
        for name, address, city, phone, lat, lng in HOSPITALS:
            profile = HOSPITAL_PROFILES.get(name)
            existing = db.fetch_one("SELECT id FROM hospitals WHERE name = %s", (name,))
            if existing:
                if profile:
                    db.execute(
                        "UPDATE hospitals SET "
                        "overview = COALESCE(NULLIF(overview, ''), %s), "
                        "emergency_phone = COALESCE(NULLIF(emergency_phone, ''), %s), "
                        "photo = %s, "
                        "hours_badge = %s, opd_hours = %s, er_hours = %s, "
                        "entrance = COALESCE(NULLIF(entrance, ''), %s), "
                        "tags = COALESCE(NULLIF(tags, ''), %s), services = %s, "
                        "departments = %s, facilities = %s WHERE id = %s",
                        (
                            profile["overview"],
                            profile["emergency_phone"],
                            hospital_photo(name),
                            profile["hours_badge"],
                            profile["opd_hours"],
                            profile["er_hours"],
                            profile["entrance"],
                            profile["tags"],
                            json.dumps(profile["services"]),
                            json.dumps(profile["departments"]),
                            json.dumps(profile["facilities"]),
                            existing["id"],
                        ),
                    )
                continue
            db.execute(
                "INSERT INTO hospitals "
                "(name, facility_type, address, city, phone, emergency_phone, overview, "
                " latitude, longitude, hours_badge, opd_hours, er_hours, entrance, tags, "
                " services, departments, facilities, photo) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    name,
                    "hospital",
                    address,
                    city,
                    phone,
                    profile.get("emergency_phone") if profile else None,
                    profile.get("overview") if profile else None,
                    lat,
                    lng,
                    profile.get("hours_badge") if profile else "Hours not confirmed",
                    profile.get("opd_hours") if profile else None,
                    profile.get("er_hours") if profile else None,
                    profile.get("entrance") if profile else None,
                    profile.get("tags") if profile else None,
                    json.dumps(profile.get("services")) if profile else None,
                    json.dumps(profile.get("departments")) if profile else None,
                    json.dumps(profile.get("facilities")) if profile else None,
                    hospital_photo(name),
                ),
            )

        for alias, canonical in HOSPITAL_PHOTO_ALIASES.items():
            photo = HOSPITAL_PHOTOS.get(canonical)
            if photo:
                db.execute(
                    "UPDATE hospitals SET photo = %s WHERE name = %s",
                    (photo, alias),
                )

        doctor_columns = (
            "hospital_id, full_name, short_name, specialty, qualification, rating, "
            "review_count, experience_years, experience_label, nmc_reg_no, license_no, "
            "languages, bio, image_url, opd_fee_usd, opd_fee_npr, followup_fee_usd, "
            "followup_fee_npr, followup_days, clinic_department, "
            "clinic_phone_primary, clinic_phone_local, clinic_hours, available"
        )
        update_columns = ", ".join(
            f"{column.strip()} = %s" for column in doctor_columns.split(",")[1:]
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

            values = (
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
            )

            existing = db.fetch_one(
                "SELECT id FROM doctors WHERE full_name = %s", (doc["full_name"],)
            )
            if existing:
                doctor_id = existing["id"]
                db.execute(
                    f"UPDATE doctors SET {update_columns} WHERE id = %s",
                    values[1:] + (doctor_id,),
                )
            else:
                doctor_id = db.execute(
                    f"INSERT INTO doctors ({doctor_columns}) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, "
                    "%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    values,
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
                slot_index = 0
                for offset in range(1, 5):
                    day = date.today() + timedelta(days=offset)
                    for slot_time in SLOT_TIMES:
                        slot_status = SLOT_STATUS_CYCLE[slot_index % len(SLOT_STATUS_CYCLE)]
                        slot_type = SLOT_TYPES[slot_index % len(SLOT_TYPES)]
                        db.execute(
                            "INSERT INTO doctor_slots "
                            "(doctor_id, slot_month, slot_day, slot_month_short, slot_date, "
                            " slot_time, slot_status, consultation_type) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                            (
                                doctor_id,
                                day.strftime("%B"),
                                str(day.day),
                                day.strftime("%b"),
                                day.isoformat(),
                                slot_time,
                                slot_status,
                                slot_type,
                            ),
                        )
                        slot_index += 1
                        added_slots += 1

        if verbose:
            print(
                f"doctors: {len(DOCTORS)} available "
                f"({added_doctors} added, {added_slots} slots added)"
            )
    finally:
        if owns_connection:
            db.close()


def seed_trauma_centers(db=None, verbose=True):
    """Insert or update the verified trauma facilities shown on the facility map."""
    owns_connection = db is None
    if owns_connection:
        db = Database()
    try:
        Database.ensure_trauma_centers_schema(db)
        current_names = {item["name"] for item in TRAUMA_HOSPITALS}
        legacy_to_remove = [
            name for name in LEGACY_TRAUMA_CENTER_NAMES if name not in current_names
        ]
        if legacy_to_remove:
            placeholders = ", ".join(["%s"] * len(legacy_to_remove))
            db.execute(
                f"DELETE FROM trauma_centers WHERE name IN ({placeholders})",
                tuple(legacy_to_remove),
            )

        for item in TRAUMA_HOSPITALS:
            capability = item["trauma_capability"]
            capability_label = TRAUMA_CAPABILITY_LABELS.get(capability, "Unverified")
            db.execute(
                "INSERT INTO trauma_centers "
                "(name, facility_type, address, city, latitude, longitude, phone, "
                "specialty, trauma_level, trauma_capability, hours_badge, "
                "emergency_available, emergency_24_7, verification_status, "
                "source_url, last_verified) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) AS new "
                "ON DUPLICATE KEY UPDATE "
                "facility_type = new.facility_type, address = new.address, city = new.city, "
                "latitude = new.latitude, longitude = new.longitude, phone = new.phone, "
                "specialty = new.specialty, trauma_level = new.trauma_level, "
                "trauma_capability = new.trauma_capability, hours_badge = new.hours_badge, "
                "emergency_available = new.emergency_available, "
                "emergency_24_7 = new.emergency_24_7, "
                "verification_status = new.verification_status, "
                "source_url = new.source_url, last_verified = new.last_verified",
                (
                    item["name"],
                    item["facility_type"],
                    item["address"],
                    item["city"],
                    item["latitude"],
                    item["longitude"],
                    item["phone"],
                    item["specialty"],
                    capability_label,
                    capability,
                    item["hours_badge"],
                    1 if item["emergency_available"] else 0,
                    1 if item["emergency_24_7"] else 0,
                    item["verification_status"],
                    item["source_url"],
                    item["last_verified"],
                ),
            )

        if verbose:
            print(f"synced {len(TRAUMA_HOSPITALS)} trauma centers")
    finally:
        if owns_connection:
            db.close()


def seed_directory_hospitals(db=None, verbose=True):
    """Insert or update the verified hospital listings in the hospitals table."""
    owns_connection = db is None
    if owns_connection:
        db = Database()
    try:
        for item in DIRECTORY_HOSPITALS:
            db.execute(
                "INSERT INTO hospitals "
                "(name, facility_type, address, city, phone, specialty, latitude, longitude, "
                "hours_badge, opd_hours, er_hours, tags, services, overview, departments, "
                " facilities, photo) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) AS new "
                "ON DUPLICATE KEY UPDATE "
                "facility_type = new.facility_type, address = new.address, city = new.city, "
                "phone = new.phone, specialty = new.specialty, latitude = new.latitude, "
                "longitude = new.longitude, hours_badge = new.hours_badge, "
                "opd_hours = new.opd_hours, er_hours = new.er_hours, "
                "tags = new.tags, services = new.services, overview = new.overview, "
                "departments = new.departments, facilities = new.facilities, photo = new.photo",
                (
                    item["name"],
                    item["facility_type"],
                    item["address"],
                    item["city"],
                    item["phone"],
                    item["specialty"],
                    item["latitude"],
                    item["longitude"],
                    item["hours_badge"],
                    item["opd_hours"],
                    item["er_hours"],
                    item["tags"],
                    json.dumps(item["services"]),
                    item["overview"],
                    json.dumps(item["departments"]),
                    json.dumps(item["facilities"]),
                    hospital_photo(item["name"]),
                ),
            )

        if verbose:
            print(f"synced {len(DIRECTORY_HOSPITALS)} directory hospitals")
    finally:
        if owns_connection:
            db.close()


def seed_pharmacy_profiles(db=None, verbose=True):
    """Fill missing profile details for pharmacy rows in the hospitals table."""
    owns_connection = db is None
    if owns_connection:
        db = Database()
    try:
        rows = db.fetch_all(
            "SELECT id, name, address, city, specialty, hours_badge, overview, "
            "opd_hours, departments, facilities FROM hospitals "
            "WHERE facility_type = 'pharmacy'"
        )
        updated = 0
        missing_values = (None, "", "null", "[]")
        for row in rows:
            if all(
                row.get(field) not in missing_values
                for field in (
                    "overview",
                    "opd_hours",
                    "departments",
                    "facilities",
                )
            ):
                continue
            profile = build_pharmacy_profile(
                row["name"],
                row["address"],
                row["city"],
                row["specialty"],
                row["hours_badge"],
            )
            db.execute(
                "UPDATE hospitals SET overview = %s, opd_hours = %s, er_hours = %s, "
                "tags = %s, services = %s, departments = %s, facilities = %s "
                "WHERE id = %s",
                (
                    profile["overview"],
                    profile["opd_hours"],
                    profile["er_hours"],
                    profile["tags"],
                    json.dumps(profile["services"]),
                    json.dumps(profile["departments"]),
                    json.dumps(profile["facilities"]),
                    row["id"],
                ),
            )
            updated += 1

        if verbose:
            print(
                f"updated {updated} pharmacy profiles"
                if updated
                else "pharmacy profiles already seeded"
            )
    finally:
        if owns_connection:
            db.close()


def seed_specialties(db=None):
    """Insert or update the sample specialty names."""
    owns_connection = db is None
    if owns_connection:
        db = Database()
    try:
        for name in SPECIALTIES:
            db.execute(
                "INSERT INTO specialties (name) VALUES (%s) AS new "
                "ON DUPLICATE KEY UPDATE name = new.name",
                (name,),
            )
    finally:
        if owns_connection:
            db.close()


def _delete_missing_rows(db, table, column, names):
    placeholders = ", ".join(["%s"] * len(names))
    db.execute(
        f"DELETE FROM {table} WHERE {column} NOT IN ({placeholders})",
        tuple(names),
    )


def _remove_non_sample_rows(db):
    """Delete seeded rows that are not part of the sample data."""
    _delete_missing_rows(db, "specialties", "name", list(SPECIALTIES))
    _delete_missing_rows(
        db, "doctors", "full_name", [doc["full_name"] for doc in DOCTORS]
    )
    _delete_missing_rows(
        db, "trauma_centers", "name", [item["name"] for item in TRAUMA_HOSPITALS]
    )


def sync_seed_data(reset=False):
    """Insert or update the sample specialties, doctors and trauma centers.

    Rows that are not part of the sample data are removed only when reset is True.
    """
    db = Database()
    try:
        Database.ensure_hospital_columns(db)
        with db.transaction():
            if reset:
                _remove_non_sample_rows(db)
            seed_specialties(db)
            seed_doctors(db, verbose=False)
            seed_trauma_centers(db, verbose=False)
            seed_directory_hospitals(db, verbose=False)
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

def seed_calendar_events():
    """Insert sample calendar events and reminders for the demo patient."""
    db = Database()
    try:
        user = db.fetch_one(
            "SELECT id FROM users WHERE email = %s", ("demo@medilink.com",)
        )
        if not user:
            print("demo user not found; skipping calendar events")
            return

        today = date.today()
        added = 0
        for item in CALENDAR_EVENT_SAMPLES:
            event_date = (today + timedelta(days=item["day_offset"])).isoformat()
            if db.fetch_one(
                "SELECT id FROM calendar_events "
                "WHERE user_id = %s AND title = %s AND event_date = %s",
                (user["id"], item["title"], event_date),
            ):
                continue
            db.execute(
                "INSERT INTO calendar_events "
                "(user_id, event_type, title, category, event_date, start_time, "
                " end_time, provider, location, reminder, notes, status) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    user["id"],
                    item["type"],
                    item["title"],
                    item["category"],
                    event_date,
                    item["start"],
                    item["end"],
                    item["provider"],
                    item["location"],
                    item["reminder"],
                    item["notes"],
                    item["status"],
                ),
            )
            added += 1

        print(
            f"added {added} calendar events"
            if added
            else "calendar events already seeded"
        )
    finally:
        db.close()


def seed_medicine_reminders():
    """Insert sample medicine reminders for the demo patient."""
    db = Database()
    try:
        user = db.fetch_one(
            "SELECT id FROM users WHERE email = %s", ("demo@medilink.com",)
        )
        if not user:
            print("demo user not found; skipping medicine reminders")
            return

        existing = db.fetch_one(
            "SELECT COUNT(*) AS total FROM medicine_reminders WHERE user_id = %s",
            (user["id"],),
        )
        if existing and existing["total"]:
            print("medicine reminders already seeded")
            return

        for medicine, dose, time, instruction in MEDICINE_REMINDER_SAMPLES:
            db.execute(
                "INSERT INTO medicine_reminders "
                "(user_id, medicine_name, dosage, reminder_time, instruction) "
                "VALUES (%s, %s, %s, %s, %s)",
                (user["id"], medicine, dose, time, instruction),
            )
        print(f"added {len(MEDICINE_REMINDER_SAMPLES)} medicine reminders")
    finally:
        db.close()


def seed_database(reset=False):
    """Create any missing tables, then insert or update the sample data."""
    Database.create_tables()
    sync_seed_data(reset=reset)
    seed_pharmacy_profiles()
    seed_users()
    link_missing_patients()
    seed_emergency_contacts()
    seed_drug_interactions()
    seed_first_aid_guides()
    seed_health_history()
    seed_calendar_events()
    seed_medicine_reminders()

    print(
        f"Synced {len(DOCTORS)} doctors, {len(SPECIALTIES)} specialties, "
        f"{len(TRAUMA_HOSPITALS)} trauma centers and "
        f"{len(DIRECTORY_HOSPITALS)} directory hospitals."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete doctors, specialties and trauma centers that are not sample data.",
    )
    seed_database(reset=parser.parse_args().reset)

    print("\nDemo logins:")
    for name, email, password, role in DEMO_USERS:
        print(f"  {email} / {password}")


if __name__ == "__main__":
    main()
