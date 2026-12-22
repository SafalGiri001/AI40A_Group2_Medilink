"""Seed the MediLink database with demo accounts, doctors, and emergency contacts.

Run with: python seed.py [--reset]
"""

import argparse
from datetime import date, timedelta

from app.models import Database, TRAUMA_CAPABILITY_LABELS, UserModel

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

DIRECTORY_HOSPITALS = [{'name': 'Bhaktapur Cancer Hospital',
  'facility_type': 'hospital',
  'address': 'Dudhpati, Bhaktapur',
  'city': 'Bhaktapur',
  'phone': '+977-01-6611532',
  'emergency_phone': None,
  'overview': 'Bhaktapur Cancer Hospital is a specialized oncology center in Dudhpati providing '
              'cancer diagnosis, chemotherapy, radiotherapy, and palliative care. It operates '
              'inpatient oncology wards alongside outpatient consultations.',
  'specialty': 'Oncology, radiation therapy & palliative care',
  'latitude': 27.6715,
  'longitude': 85.4243,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Mon-Fri, 8:30 AM - 4:00 PM; closed Sat-Sun',
  'er_hours': 'Open 24 hours',
  'entrance': 'Dudhpati main gate, Bhaktapur',
  'tags': 'hospital, specialty',
  'services': ['Medical Oncology',
               'Surgical Oncology',
               'Radiation Oncology',
               'Chemotherapy',
               'Palliative Care',
               'Emergency Care'],
  'departments': [{'name': 'Medical Oncology',
                   'tags': 'oncology, chemotherapy',
                   'doctor': '',
                   'role': ''},
                  {'name': 'Surgical Oncology',
                   'tags': 'surgery, oncology',
                   'doctor': '',
                   'role': ''}],
  'facilities': [{'name': 'ICU', 'desc': 'Intensive and critical care units'},
                 {'name': 'Palliative Ward', 'desc': 'Dedicated inpatient palliative care beds'},
                 {'name': 'Pharmacy', 'desc': 'On-site hospital pharmacy service'}]},
 {'name': 'Nagarik Community Teaching Hospital',
  'facility_type': 'hospital',
  'address': 'Gatthaghar, Bhaktapur',
  'city': 'Bhaktapur',
  'phone': '+977-01-6637700',
  'emergency_phone': None,
  'overview': 'Nagarik Community Teaching Hospital is a community multispecialty teaching hospital '
              'located in Gatthaghar, Bhaktapur. It supports clinical training and general '
              'inpatient and outpatient healthcare.',
  'specialty': None,
  'latitude': 27.6735853,
  'longitude': 85.3749053,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Gatthaghar highway access, Bhaktapur',
  'tags': 'hospital, general',
  'services': ['General Medicine',
               'Surgery',
               'Pediatrics',
               'Obstetrics & Gynecology',
               'Laboratory',
               'Pharmacy'],
  'departments': [],
  'facilities': [{'name': 'Emergency Ward', 'desc': 'Round-the-clock emergency reception'},
                 {'name': 'Laboratory', 'desc': 'Clinical diagnostic testing lab'},
                 {'name': 'Pharmacy', 'desc': 'On-site medicine dispensing'}]},
 {'name': 'Shahid Dharmabhakta National Transplant Center',
  'facility_type': 'hospital',
  'address': 'Dudhpati, Bhaktapur',
  'city': 'Bhaktapur',
  'phone': '+977-01-6614709',
  'emergency_phone': None,
  'overview': 'Shahid Dharmabhakta National Transplant Center is a specialized national center in '
              'Dudhpati focused on organ failure care, dialysis, and organ transplantation. It '
              'provides specialized nephrology, hepatology, cardiology, and surgical services.',
  'specialty': 'Organ transplantation, nephrology & dialysis',
  'latitude': 27.6726092,
  'longitude': 85.4175418,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 9:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Dudhpati compound, Bhaktapur',
  'tags': 'hospital, specialty',
  'services': ['Kidney Transplantation',
               'Liver Transplantation',
               'Hemodialysis',
               'Nephrology',
               'Cardiology',
               'Pathology'],
  'departments': [{'name': 'Urology and Transplant',
                   'tags': 'transplant, urology',
                   'doctor': '',
                   'role': ''},
                  {'name': 'Nephrology', 'tags': 'dialysis, kidney', 'doctor': '', 'role': ''}],
  'facilities': [{'name': 'Dialysis Unit', 'desc': 'Hemodialysis and renal care unit'},
                 {'name': 'Pathology Lab', 'desc': 'Clinical and transplant diagnostic lab'},
                 {'name': 'Radiology', 'desc': 'Medical imaging and diagnostics'}]},
 {'name': 'Siddhi Memorial Hospital',
  'facility_type': 'hospital',
  'address': 'Bhimsensthan, Bhaktapur',
  'city': 'Bhaktapur',
  'phone': '+977-01-5971442',
  'emergency_phone': None,
  'overview': 'Siddhi Memorial Hospital operates under Siddhi Memorial Foundation in Bhimsenthan, '
              'Bhaktapur, serving women and children. It provides maternal and pediatric '
              'healthcare in the community.',
  'specialty': 'Maternal & pediatric care',
  'latitude': 27.67154,
  'longitude': 85.43218,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Bhimsenthan, Adarsha Bus Stop area, Bhaktapur',
  'tags': 'hospital, specialty',
  'services': ['Pediatrics',
               'Obstetrics & Gynecology',
               'Maternal Care',
               'Child Health',
               'Outpatient Care',
               'Inpatient Care'],
  'departments': [],
  'facilities': [{'name': 'Maternity Ward', 'desc': 'Inpatient care for mothers and newborns'},
                 {'name': 'Pediatric Ward', 'desc': 'Dedicated inpatient care for children'},
                 {'name': 'Outpatient Clinic',
                  'desc': 'Scheduled maternal and child consultations'}]},
 {'name': "Kanti Children's Hospital",
  'facility_type': 'hospital',
  'address': 'Maharajgunj, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-4531557',
  'emergency_phone': '+977-01-4531832',
  'overview': "Kanti Children's Hospital is a major public pediatric referral and teaching "
              'hospital in Maharajgunj, Kathmandu. It delivers specialized medical and surgical '
              'care for infants and children.',
  'specialty': 'Pediatrics, neonatology & pediatric surgery',
  'latitude': 27.73472,
  'longitude': 85.32861,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Maharajgunj Road, Kathmandu',
  'tags': 'hospital, specialty',
  'services': ['Paediatric Emergency',
               'Neonatology',
               'NICU',
               'PICU',
               'Paediatric Surgery',
               'Paediatric Cardiology'],
  'departments': [],
  'facilities': [{'name': 'PICU', 'desc': 'Pediatric intensive care unit'},
                 {'name': 'NICU', 'desc': 'Neonatal intensive care unit'},
                 {'name': 'Radiology', 'desc': 'Pediatric diagnostic imaging and lab'}]},
 {'name': 'Kathmandu Model Hospital',
  'facility_type': 'hospital',
  'address': 'Pradarshani Marg, Bagbazaar, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-5340805',
  'emergency_phone': None,
  'overview': 'Kathmandu Model Hospital is a general hospital on Pradarshani Marg in Bagbazaar '
              'offering multispecialty outpatient and inpatient services. Its departments span '
              'medicine, surgery, pediatrics, and diagnostics.',
  'specialty': None,
  'latitude': 27.7026832,
  'longitude': 85.3201142,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Pradarshani Marg, Bagbazaar, Kathmandu',
  'tags': 'hospital, general',
  'services': ['Internal Medicine',
               'Surgery',
               'Pediatrics',
               'Obstetrics & Gynecology',
               'Orthopedics',
               'Pathology'],
  'departments': [],
  'facilities': [{'name': 'Emergency Department', 'desc': '24-hour emergency medical care'},
                 {'name': 'Pathology', 'desc': 'Diagnostic laboratory services'},
                 {'name': 'Physiotherapy', 'desc': 'Rehabilitation and physical therapy'}]},
 {'name': 'Manmohan Memorial Medical College & Teaching Hospital',
  'facility_type': 'hospital',
  'address': 'Swoyambhu-15, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-5970594',
  'emergency_phone': '+977-01-5970594',
  'overview': 'Manmohan Memorial Medical College & Teaching Hospital operates in Swoyambhu, '
              'Kathmandu, providing teaching-hospital medical and emergency care. It supports '
              'clinical training alongside ambulance and emergency response.',
  'specialty': None,
  'latitude': 27.71645,
  'longitude': 85.29012,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 6:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Swoyambhu Ward 15, Kathmandu',
  'tags': 'hospital, general',
  'services': ['General Medicine',
               'Surgery',
               'Emergency Care',
               'Diagnostics',
               'Inpatient Care',
               'Outpatient Care'],
  'departments': [],
  'facilities': [{'name': 'Ambulance', 'desc': 'Hospital ambulance dispatch service'},
                 {'name': 'Emergency Unit', 'desc': '24-hour emergency clinical care'},
                 {'name': 'Teaching Wards', 'desc': 'Academic inpatient medical wards'}]},
 {'name': 'Nepal Eye Hospital',
  'facility_type': 'hospital',
  'address': 'Tripureshwor, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-5350691',
  'emergency_phone': None,
  'overview': 'Nepal Eye Hospital is a specialized ophthalmology hospital in Tripureshwor, '
              'Kathmandu, offering comprehensive eye exams, cataract surgery, and subspecialty eye '
              'clinics. It operates 24/7 emergency eye care alongside daytime clinics.',
  'specialty': 'Ophthalmology, cataract surgery & eye care',
  'latitude': 27.6929907,
  'longitude': 85.3136986,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 9:00 AM - 3:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Tripureshwor main road, Kathmandu',
  'tags': 'hospital, specialty',
  'services': ['Cataract Surgery',
               'Retina Clinic',
               'Glaucoma Clinic',
               'Cornea Clinic',
               'Pediatric Ophthalmology',
               'Pathology Lab'],
  'departments': [],
  'facilities': [{'name': 'Optical Shop',
                  'desc': 'On-site prescription eyewear and optical dispensing'},
                 {'name': 'Pathology Lab', 'desc': 'Diagnostic testing and imaging unit'},
                 {'name': 'Eye Emergency', 'desc': '24/7 emergency eye care unit'}]},
 {'name': 'Om Hospital & Research Centre',
  'facility_type': 'hospital',
  'address': 'Chabahil, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-4566178',
  'emergency_phone': '+977-01-4580000',
  'overview': 'Om Hospital and Research Center is a private hospital in Chabahil, Kathmandu, '
              'offering multi-specialty medical, surgical, and critical care services. Its '
              'facilities include a critical care ICU, imaging, and hemodialysis.',
  'specialty': None,
  'latitude': 27.7213271,
  'longitude': 85.3447372,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'KMC Ward No. 7, Chabahil, Kathmandu',
  'tags': 'hospital, general',
  'services': ['General Medicine',
               'Surgery',
               'Hemodialysis',
               'Pathology',
               'Digestive Care',
               'Emergency Care'],
  'departments': [],
  'facilities': [{'name': 'ICU', 'desc': '24/7 critical care intensive care unit'},
                 {'name': 'MRI & CT Scan', 'desc': 'MRI and 64-slice CT diagnostic imaging'},
                 {'name': 'Ambulance', 'desc': 'Emergency ambulance and rescue support'}]},
 {'name': "Paropakar Maternity & Women's Hospital",
  'facility_type': 'hospital',
  'address': 'Thapathali, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-5353276',
  'emergency_phone': None,
  'overview': "Paropakar Maternity and Women's Hospital is a public women's and maternity hospital "
              'on Maternity Hospital Road in Thapathali, Kathmandu. It specializes in obstetrics, '
              'gynecology, and neonatology.',
  'specialty': 'Obstetrics, gynecology & neonatology',
  'latitude': 27.6893461,
  'longitude': 85.318916,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Maternity Hospital Road, Thapathali, Kathmandu',
  'tags': 'hospital, specialty',
  'services': ['Obstetrics & Gynecology',
               'Neonatology',
               'Radiology',
               'Pathology',
               'Anesthesia',
               'Maternity Care'],
  'departments': [],
  'facilities': [{'name': 'Maternity Wards', 'desc': 'Inpatient obstetric and postnatal wards'},
                 {'name': 'Radiology & Pathology', 'desc': "Women's health diagnostic services"},
                 {'name': 'Staff Quarters',
                  'desc': 'On-site residential facilities for medical staff'}]},
 {'name': 'Shahid Gangalal National Heart Centre',
  'facility_type': 'hospital',
  'address': 'Bansbari, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-4371322',
  'emergency_phone': None,
  'overview': 'Sahid Gangalal National Heart Centre is a specialized cardiac hospital in Bansbari, '
              'Kathmandu, dedicated to cardiovascular medicine and heart care. It serves as a '
              'national referral center for heart conditions.',
  'specialty': 'Cardiology & cardiac care',
  'latitude': 27.7459689,
  'longitude': 85.3438355,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Bansbari, Kathmandu',
  'tags': 'hospital, specialty',
  'services': ['Cardiology',
               'Cardiac Diagnostics',
               'Emergency Cardiac Care',
               'Inpatient Care',
               'Outpatient Care',
               'Laboratory'],
  'departments': [],
  'facilities': [{'name': 'Cardiac Care Unit', 'desc': 'Specialized heart care and monitoring'},
                 {'name': 'Emergency Unit', 'desc': '24-hour cardiac emergency services'},
                 {'name': 'Diagnostic Lab', 'desc': 'Cardiac and clinical lab testing'}]},
 {'name': 'Sukraraj Tropical & Infectious Disease Hospital',
  'facility_type': 'hospital',
  'address': 'Teku, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-4253396',
  'emergency_phone': None,
  'overview': 'Sukraraj Tropical and Infectious Disease Hospital is a public hospital in Teku, '
              'Kathmandu, focused on tropical and infectious diseases alongside general medicine '
              'and surgery. It maintains 24/7 emergency, laboratory, and pharmacy services.',
  'specialty': 'Infectious & tropical diseases',
  'latitude': 27.6947951,
  'longitude': 85.3064867,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Teku, Kathmandu',
  'tags': 'hospital, specialty',
  'services': ['Infectious Disease Care',
               'General & Internal Medicine',
               'General & Laparoscopic Surgery',
               'Emergency & Trauma Care',
               'Molecular Pathology & Clinical Lab',
               'Pharmacy'],
  'departments': [{'name': 'General & Internal Medicine',
                   'tags': 'medicine, infectious disease',
                   'doctor': '',
                   'role': ''},
                  {'name': 'General & Laparoscopic Surgery',
                   'tags': 'surgery, laparoscopic',
                   'doctor': '',
                   'role': ''}],
  'facilities': [{'name': 'Molecular Pathology Lab',
                  'desc': '24/7 infectious and clinical laboratory'},
                 {'name': '24/7 Pharmacy', 'desc': 'Round-the-clock hospital pharmacy'},
                 {'name': 'Emergency Unit', 'desc': '24/7 emergency and trauma care'}]},
 {'name': 'Tilganga Institute of Ophthalmology',
  'facility_type': 'hospital',
  'address': 'Gaushala, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-5970048',
  'emergency_phone': None,
  'overview': 'Tilganga Institute of Ophthalmology is a specialized eye hospital near Bagmati '
              'Bridge in Gaushala, Kathmandu, offering comprehensive eye care and subspecialty '
              'clinics. It provides 24/7 emergency eye services, corneal transplant care, and '
              'refractive surgery.',
  'specialty': 'Ophthalmology, cornea transplant & refractive surgery',
  'latitude': 27.7053593,
  'longitude': 85.350669,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 7:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Near Bagmati Bridge, Gaushala, Kathmandu',
  'tags': 'hospital, specialty',
  'services': ['Cataract & IOL Clinic',
               'Cornea Clinic',
               'Retina Clinic',
               'Glaucoma Clinic',
               'Refractive Surgery',
               'Pediatric Ophthalmology'],
  'departments': [],
  'facilities': [{'name': 'Eye Bank', 'desc': 'Corneal tissue banking and transplant support'},
                 {'name': '24/7 Eye Emergency', 'desc': 'Round-the-clock emergency eye care'},
                 {'name': 'Optometry & Vision Unit',
                  'desc': 'Refraction and vision therapy services'}]},
 {'name': 'Vayodha Hospital',
  'facility_type': 'hospital',
  'address': 'Balkhu, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-5385013',
  'emergency_phone': None,
  'overview': 'Vayodha Hospital is a private general hospital in Balkhu, Kathmandu, providing '
              'inpatient, outpatient, and emergency healthcare. It serves residents along the Ring '
              'Road corridor in western Kathmandu.',
  'specialty': None,
  'latitude': 27.6842983,
  'longitude': 85.2983088,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Balkhu, Kathmandu',
  'tags': 'hospital, general',
  'services': ['General Medicine',
               'Surgery',
               'Emergency Care',
               'Inpatient Care',
               'Outpatient Care',
               'Diagnostics'],
  'departments': [],
  'facilities': [{'name': 'Emergency Department', 'desc': '24-hour emergency medical care'},
                 {'name': 'Inpatient Wards', 'desc': 'General and surgical admission wards'},
                 {'name': 'Diagnostic Unit', 'desc': 'Clinical lab and imaging support'}]},
 {'name': 'Anandaban Hospital',
  'facility_type': 'hospital',
  'address': 'Lele, Lalitpur',
  'city': 'Lalitpur',
  'phone': '+977-01-6218398',
  'emergency_phone': None,
  'overview': 'Anandaban Hospital is operated by The Leprosy Mission in Lele, Lalitpur, providing '
              'specialized leprosy care alongside general and outpatient services. It also offers '
              'outpatient orthopedic and dermatology care.',
  'specialty': 'Leprosy care, dermatology & orthopedic rehabilitation',
  'latitude': 27.5769255,
  'longitude': 85.3153082,
  'hours_badge': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': None,
  'entrance': 'Lele, southern Lalitpur',
  'tags': 'hospital, specialty',
  'services': ['Leprosy Care',
               'Dermatology',
               'Orthopedics',
               'General Care',
               'Outpatient Services',
               'Rehabilitation'],
  'departments': [],
  'facilities': [{'name': 'Outpatient Clinic', 'desc': 'Dermatology, orthopedic, and general OPD'},
                 {'name': 'Rehabilitation Unit',
                  'desc': 'Physical and reconstructive care support'},
                 {'name': 'Inpatient Wards', 'desc': 'Specialized inpatient care wards'}]},
 {'name': 'Mental Hospital Lagankhel',
  'facility_type': 'hospital',
  'address': 'Lagankhel, Lalitpur',
  'city': 'Lalitpur',
  'phone': '+977-01-5521333',
  'emergency_phone': None,
  'overview': 'Mental Hospital Lagankhel is a specialized psychiatric hospital in Lagankhel, '
              'Lalitpur, dedicated to mental health care. It provides inpatient and outpatient '
              'psychiatric services along with emergency care.',
  'specialty': 'Psychiatry & mental health',
  'latitude': 27.6679618,
  'longitude': 85.3224063,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Lagankhel, Lalitpur',
  'tags': 'hospital, specialty',
  'services': ['Psychiatry',
               'Mental Health Counseling',
               'Inpatient Care',
               'Outpatient Care',
               'Emergency Care',
               'Laboratory'],
  'departments': [],
  'facilities': [{'name': 'Psychiatric Wards', 'desc': 'Inpatient mental health care wards'},
                 {'name': 'Outpatient Clinic', 'desc': 'Psychiatric consultations and follow-up'},
                 {'name': 'Emergency Unit', 'desc': '24-hour emergency mental health support'}]},
 {'name': 'MIDAT Hospital',
  'facility_type': 'hospital',
  'address': 'Lagankhel-06, Lalitpur',
  'city': 'Lalitpur',
  'phone': '+977-01-5447370',
  'emergency_phone': None,
  'overview': 'MIDAT Hospital is a private hospital in Lagankhel, Lalitpur, offering general '
              'medical, surgical, and diagnostic care. It serves patients in central Lalitpur with '
              'inpatient and outpatient services.',
  'specialty': None,
  'latitude': 27.6668139,
  'longitude': 85.3248909,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Lagankhel-06, Lalitpur',
  'tags': 'hospital, general',
  'services': ['General Medicine',
               'Surgery',
               'Emergency Care',
               'Outpatient Care',
               'Inpatient Care',
               'Laboratory'],
  'departments': [],
  'facilities': [{'name': 'Emergency Care', 'desc': 'Round-the-clock emergency reception'},
                 {'name': 'Diagnostic Lab', 'desc': 'Routine clinical laboratory testing'},
                 {'name': 'Inpatient Wards', 'desc': 'General inpatient admission rooms'}]},
 {'name': 'Nepal Cancer Hospital & Research Centre',
  'facility_type': 'hospital',
  'address': 'Harisiddhi, Lalitpur',
  'city': 'Lalitpur',
  'phone': '+977-01-5971666',
  'emergency_phone': None,
  'overview': 'Nepal Cancer Hospital & Research Center is a specialized cancer hospital in '
              'Harisiddhi, Lalitpur, focused on oncology treatment and research. It provides '
              'comprehensive cancer diagnosis and therapy in Lalitpur.',
  'specialty': 'Oncology & cancer treatment',
  'latitude': 27.6434652,
  'longitude': 85.3388989,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Harisiddhi, Lalitpur',
  'tags': 'hospital, specialty',
  'services': ['Medical Oncology',
               'Surgical Oncology',
               'Radiation Therapy',
               'Chemotherapy',
               'Diagnostics',
               'Palliative Care'],
  'departments': [],
  'facilities': [{'name': 'Oncology Wards', 'desc': 'Specialized inpatient cancer care'},
                 {'name': 'Diagnostic Imaging', 'desc': 'Cancer screening and diagnostic services'},
                 {'name': 'Pharmacy', 'desc': 'Oncology and general pharmacy support'}]},
 {'name': 'Sumeru Hospital',
  'facility_type': 'hospital',
  'address': 'Dhapakhel, Lalitpur',
  'city': 'Lalitpur',
  'phone': '+977-01-5275377',
  'emergency_phone': None,
  'overview': 'Sumeru Hospital is a private hospital in Dhapakhel, Lalitpur, offering general '
              'medical care alongside hemodialysis and kidney transplant services. It provides '
              '24-hour emergency care, ICU support, and laboratory testing.',
  'specialty': None,
  'latitude': 27.6448192,
  'longitude': 85.3257508,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Dhapakhel, Lalitpur',
  'tags': 'hospital, general',
  'services': ['General Medicine',
               'General Surgery',
               'Gynaecology & Obstetrics',
               'Hemodialysis',
               'Kidney Transplant Surgery',
               'Laboratory'],
  'departments': [{'name': 'General Medicine',
                   'tags': 'medicine, internal',
                   'doctor': '',
                   'role': ''},
                  {'name': 'General Surgery',
                   'tags': 'surgery, general',
                   'doctor': '',
                   'role': ''}],
  'facilities': [{'name': 'ICU', 'desc': 'Intensive care unit support'},
                 {'name': 'Ambulance', 'desc': 'Hospital ambulance service'},
                 {'name': 'Dialysis Unit', 'desc': 'Hemodialysis treatment facility'}]},
 {'name': 'Ayurveda Hospital Naradevi',
  'facility_type': 'hospital',
  'address': 'Naradevi, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-5356883',
  'emergency_phone': None,
  'overview': 'Ayurveda Hospital Naradevi is a public Ayurvedic hospital in Naradevi, Kathmandu, '
              'providing traditional inpatient and outpatient Ayurvedic treatment. It offers '
              'Panchakarma therapies, herbal dispensing, and diagnostic support.',
  'specialty': 'Ayurvedic medicine & holistic care',
  'latitude': 27.70764,
  'longitude': 85.30691,
  'hours_badge': 'Sun-Fri, 10:00 AM - 5:00 PM; closed Sat',
  'opd_hours': 'Sun-Fri, 10:00 AM - 5:00 PM; closed Sat',
  'er_hours': None,
  'entrance': 'Naradevi, Kathmandu',
  'tags': 'hospital, specialty',
  'services': ['Ayurvedic Medicine',
               'Panchakarma Therapy',
               'Outpatient Care',
               'Inpatient Care',
               'Herbal Dispensary',
               'Laboratory'],
  'departments': [],
  'facilities': [{'name': 'Ayurvedic OPD', 'desc': 'Outpatient Ayurvedic consultations'},
                 {'name': 'Therapy Unit', 'desc': 'Traditional Ayurvedic treatment rooms'},
                 {'name': 'Dispensary', 'desc': 'On-site Ayurvedic medicine dispensing'}]},
 {'name': 'Blue Cross Hospital',
  'facility_type': 'hospital',
  'address': 'Tripura Marg, Tripureshwor, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-5319227',
  'emergency_phone': None,
  'overview': 'Blue Cross Hospital is a private general hospital on Tripura Marg in Tripureshwor, '
              'Kathmandu, providing inpatient, outpatient, and emergency medical services. It '
              'offers general medicine, diagnostics, and round-the-clock emergency care.',
  'specialty': None,
  'latitude': 27.693815,
  'longitude': 85.315178,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Tripura Marg, Tripureshwor, Kathmandu',
  'tags': 'hospital, general',
  'services': ['General Medicine',
               'Emergency Care',
               'Outpatient Care',
               'Inpatient Care',
               'Laboratory',
               'Pharmacy'],
  'departments': [],
  'facilities': [{'name': 'Emergency Unit', 'desc': '24-hour emergency care'},
                 {'name': 'Diagnostic Lab', 'desc': 'Clinical laboratory services'},
                 {'name': 'Pharmacy', 'desc': 'On-site hospital pharmacy'}]},
 {'name': 'Chirayu National Hospital & Medical Institute',
  'facility_type': 'hospital',
  'address': 'Basundhara-03, Ring Road, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-5905888',
  'emergency_phone': None,
  'overview': 'Chirayu National Hospital & Medical Institute is a private general hospital in '
              'Basundhara, Kathmandu, offering multi-specialty medical and surgical care. It '
              'provides inpatient wards, 24/7 emergency response, and diagnostic services.',
  'specialty': None,
  'latitude': 27.741439,
  'longitude': 85.334001,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Ring Road, Narayan Gopal Chowk, Basundhara-03, Kathmandu',
  'tags': 'hospital, general',
  'services': ['General Medicine',
               'Surgery',
               'Emergency Care',
               'Inpatient Care',
               'Outpatient Care',
               'Diagnostics'],
  'departments': [],
  'facilities': [{'name': 'Emergency Department', 'desc': '24-hour emergency medical services'},
                 {'name': 'ICU', 'desc': 'Intensive care unit'},
                 {'name': 'Diagnostic Lab', 'desc': 'Laboratory and imaging support'}]},
 {'name': 'Green City Hospital',
  'facility_type': 'hospital',
  'address': 'Basundhara, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-4981133',
  'emergency_phone': None,
  'overview': 'Green City Hospital is a private hospital in Basundhara, Kathmandu, providing '
              'general medical, surgical, and emergency care. It operates outpatient clinics, '
              'inpatient wards, and diagnostic facilities with 24/7 emergency services.',
  'specialty': None,
  'latitude': 27.737187,
  'longitude': 85.320762,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Mon-Fri, 7:00 AM - 8:00 PM; Sat-Sun, 10:00 AM - 5:00 PM',
  'er_hours': 'Open 24 hours',
  'entrance': 'Basundhara, Kathmandu',
  'tags': 'hospital, general',
  'services': ['General Medicine',
               'Surgery',
               'Emergency Care',
               'Inpatient Care',
               'Outpatient Care',
               'Laboratory'],
  'departments': [],
  'facilities': [{'name': 'Emergency Unit', 'desc': 'Round-the-clock emergency care'},
                 {'name': 'Inpatient Wards', 'desc': 'General and surgical wards'},
                 {'name': 'Pharmacy', 'desc': 'On-site medicine dispensing'}]},
 {'name': 'Helping Hands Community Hospital',
  'facility_type': 'hospital',
  'address': 'Chabahil, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-4573518',
  'emergency_phone': None,
  'overview': 'Helping Hands Community Hospital is a charitable general hospital in Chabahil, '
              'Kathmandu, delivering accessible outpatient and inpatient healthcare. It supports '
              'routine medical consultations, 24/7 emergency care, and diagnostics.',
  'specialty': None,
  'latitude': 27.719839,
  'longitude': 85.345736,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Chabahil, Kathmandu',
  'tags': 'hospital, general',
  'services': ['General Medicine',
               'Outpatient Care',
               'Inpatient Care',
               'Emergency Care',
               'Laboratory',
               'Pharmacy'],
  'departments': [],
  'facilities': [{'name': 'Outpatient Clinic', 'desc': 'General medical consultations'},
                 {'name': 'Emergency Care', 'desc': '24-hour emergency reception'},
                 {'name': 'Diagnostic Lab', 'desc': 'Clinical lab testing'}]},
 {'name': 'Bajrabarahi Chapagaun Hospital',
  'facility_type': 'hospital',
  'address': 'Chapagaun, Godawari Municipality-11, Lalitpur',
  'city': 'Lalitpur',
  'phone': '+977-01-5574035',
  'emergency_phone': None,
  'overview': 'Bajrabarahi Chapagaun Hospital is a provincial community hospital in Godawari-11, '
              'Chapagaun, Lalitpur, providing general medical and outpatient services. It offers '
              '24-hour emergency care, inpatient wards, dental services, and diagnostic support.',
  'specialty': None,
  'latitude': 27.603989,
  'longitude': 85.325077,
  'hours_badge': 'Open 24 hours',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': 'Open 24 hours',
  'entrance': 'Bajrabarahi, Godawari Municipality-11, Lalitpur',
  'tags': 'hospital, general',
  'services': ['General Medicine',
               'Outpatient Care',
               'Inpatient Care',
               'Emergency Care',
               'Dental Care',
               'Laboratory'],
  'departments': [],
  'facilities': [{'name': 'Emergency Unit', 'desc': '24-hour emergency medical care'},
                 {'name': 'Outpatient Clinic', 'desc': 'General medical consultations'},
                 {'name': 'Laboratory', 'desc': '24-hour diagnostic lab and pharmacy support'}]},
 {'name': 'Manmohan Memorial Community Hospital',
  'facility_type': 'hospital',
  'address': 'Dakchhinkali Road, Pharping, Kathmandu',
  'city': 'Kathmandu',
  'phone': '+977-01-4710033',
  'emergency_phone': None,
  'overview': 'Manmohan Memorial Community Hospital is a community hospital on Dakchhinkali Road '
              'in Pharping, Kathmandu district. It provides general healthcare and outpatient '
              'consultations for communities in the southern Kathmandu belt.',
  'specialty': None,
  'latitude': 27.610063,
  'longitude': 85.268188,
  'hours_badge': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'opd_hours': 'Sun-Fri, 8:00 AM - 5:00 PM; closed Sat',
  'er_hours': None,
  'entrance': 'Dakchhinkali Road near Area Police Office, Pharping',
  'tags': 'hospital, general',
  'services': ['General Medicine',
               'Outpatient Care',
               'Emergency Care',
               'Laboratory',
               'Pharmacy',
               'Basic Diagnostics'],
  'departments': [],
  'facilities': [{'name': 'Outpatient Clinic', 'desc': 'Community outpatient consultations'},
                 {'name': 'Pharmacy', 'desc': 'On-site medicine dispensing'},
                 {'name': 'Diagnostic Lab', 'desc': 'Basic clinical testing'}]}]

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
# Placeholder rows created by early doctor seeds; rename them to the verified
# trauma-center names before syncing the verified facilities below.
HOSPITAL_RENAMES = {
    "Teaching Hospital, Maharajgunj": "Tribhuvan University Teaching Hospital (TUTH)",
    "Patan Academy of Health Sciences": "Patan Hospital",
    "KIST Medical College": "KIST Medical College Teaching Hospital",
    "Civil Service Hospital": "Civil Service Hospital of Nepal",
}

# Verified trauma centers that also back the practice hospitals listed for doctors.
DOCTOR_HOSPITAL_NAMES = (
    "Norvic International Hospital",
    "Grande International Hospital",
    "Bir Hospital",
    "Tribhuvan University Teaching Hospital (TUTH)",
    "Patan Hospital",
    "KIST Medical College Teaching Hospital",
    "Civil Service Hospital of Nepal",
    "B&B Hospital",
)

DOCTOR_IMAGE = "/static/images/doctors/default-doctor.svg"

# (name, specialty, qualification, hospital, experience_years, fee_npr, available)
DOCTOR_ROWS = [
    ("Dr. Aarav Shrestha", "Cardiology", "MBBS, MD Cardiology", "Norvic International Hospital", 14, 1200, 1),
    ("Dr. Binita Gurung", "Cardiology", "MBBS, MD Cardiology", "Grande International Hospital", 9, 1000, 1),
    ("Dr. Prakash Adhikari", "Cardiology", "MBBS, MD Cardiology", "Bir Hospital", 18, 1400, 0),
    ("Dr. Sunita Maharjan", "Cardiology", "MBBS, MD Cardiology", "Tribhuvan University Teaching Hospital (TUTH)", 11, 1100, 1),
    ("Dr. Eshan Maharjan", "Neurology", "MBBS, DM Neurology", "Tribhuvan University Teaching Hospital (TUTH)", 16, 1500, 1),
    ("Dr. Rajeshwari Thapa", "Neurology", "MBBS, DM Neurology", "Norvic International Hospital", 12, 1350, 0),
    ("Dr. Bikram Karki", "Neurology", "MBBS, DM Neurology", "Bir Hospital", 7, 1250, 1),
    ("Dr. Deepika Rai", "Pediatrics", "MBBS, MD Pediatrics", "Patan Hospital", 7, 700, 1),
    ("Dr. Suman Bhattarai", "Pediatrics", "MBBS, MD Pediatrics", "KIST Medical College Teaching Hospital", 10, 750, 1),
    ("Dr. Anjali Shrestha", "Pediatrics", "MBBS, MD Pediatrics", "Civil Service Hospital of Nepal", 5, 600, 0),
    ("Dr. Nirmal Tamang", "Pediatrics", "MBBS, MD Pediatrics", "B&B Hospital", 13, 800, 1),
    ("Dr. Chirag Thapa", "Orthopedics", "MBBS, MS Orthopedics", "B&B Hospital", 11, 900, 0),
    ("Dr. Santosh Yadav", "Orthopedics", "MBBS, MS Orthopedics", "Patan Hospital", 15, 1100, 1),
    ("Dr. Kabita Gurung", "Orthopedics", "MBBS, MS Orthopedics", "Tribhuvan University Teaching Hospital (TUTH)", 8, 850, 1),
    ("Dr. Roshani Shakya", "Dermatology", "MBBS, MD Dermatology", "Grande International Hospital", 9, 800, 1),
    ("Dr. Dipak Raj Pandey", "Dermatology", "MBBS, MD Dermatology", "Norvic International Hospital", 6, 700, 0),
    ("Dr. Shristi Maharjan", "Dermatology", "MBBS, MD Dermatology", "Civil Service Hospital of Nepal", 12, 900, 1),
    ("Dr. Fabiola Shrestha", "General Medicine", "MBBS, MD Internal Medicine", "Civil Service Hospital of Nepal", 5, 600, 1),
    ("Dr. Gaurav Adhikari", "General Medicine", "MBBS, MD Internal Medicine", "Bir Hospital", 12, 700, 0),
    ("Dr. Laxmi Tamang", "General Medicine", "MBBS, MD Internal Medicine", "KIST Medical College Teaching Hospital", 9, 650, 1),
    ("Dr. Mohan Prasad Sharma", "General Medicine", "MBBS, MD Internal Medicine", "Patan Hospital", 17, 750, 1),
    ("Dr. Ishwar Prasad Yadav", "ENT", "MBBS, MS ENT", "KIST Medical College Teaching Hospital", 8, 700, 1),
    ("Dr. Nisha Gurung", "ENT", "MBBS, MS ENT", "Grande International Hospital", 6, 650, 0),
    ("Dr. Ramesh Khadka", "ENT", "MBBS, MS ENT", "B&B Hospital", 14, 800, 1),
]


SEED_REVIEWS = (
    ("Aarav Sharma", 5, "Clear explanation and a very reassuring consultation."),
    ("Sita Gurung", 5, "The doctor listened carefully and explained the plan clearly."),
    ("Bikash Thapa", 5, "Short waiting time and a thorough check-up."),
    ("Maya Karki", 5, "Answered all my questions patiently."),
    ("Rohan Shrestha", 4, "Good experience overall, with helpful follow-up advice."),
)


class DoctorCatalog:
    """Build doctor rows and hospital departments from the compact seed data."""

    @staticmethod
    def _doctor_profile(name, specialty, qualification, hospital, years, fee_npr, available):
        """Fill the full doctor row from the compact search-page data."""
        fee_usd = max(10, round(fee_npr / 30))
        reviews = list(SEED_REVIEWS)
        return {
            "full_name": name,
            "short_name": name,
            "qualification": qualification,
            "hospital": hospital,
            "experience_years": years,
            "experience_label": f"{years} years experience",
            "available": available,
            "rating": round(
                sum(rating for _, rating, _ in reviews) / len(reviews), 1
            ),
            "review_count": len(reviews),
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
            "reviews": reviews,
        }

    @staticmethod
    def _doctor_hospital_departments():
        """Department rows for hospitals that only exist to host seeded doctors."""
        rows = []
        seen = set()
        for doctor in DOCTORS:
            specialties = doctor.get("specialties") or ["General Medicine"]
            department = f"{specialties[0]} Department"
            key = (doctor["hospital"], department, doctor["full_name"])
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                {
                    "hospital": doctor["hospital"],
                    "name": department,
                    "tags": doctor["qualification"],
                    "doctor": doctor["full_name"],
                    "role": "Consultant",
                }
            )
        return rows


_doctor_profile = DoctorCatalog._doctor_profile
DOCTORS = [_doctor_profile(*row) for row in DOCTOR_ROWS]
_doctor_hospital_departments = DoctorCatalog._doctor_hospital_departments


SPECIALTIES = (
    "Cardiology",
    "Neurology",
    "Pediatrics",
    "Orthopedics",
    "Dermatology",
    "General Medicine",
    "ENT",
)


class DoctorSlotSchedule:
    """Roll out upcoming doctor slots for the seeded doctors."""

    SLOT_TIMES = ["09:00 AM", "10:30 AM", "01:30 PM", "03:30 PM"]
    SLOT_TYPES = ("In-person OPD", "Online / Virtual Consultation")
    SLOT_STATUS_CYCLE = ("available", "available", "booked", "available", "unavailable")
    SLOT_LOOKAHEAD_DAYS = 4

    @classmethod
    def _missing_slot_entries(cls, today, existing_slots):
        """Return (date, time) pairs missing from the next few days."""
        existing = {
            (str(row["slot_date"])[:10], row["slot_time"])
            for row in existing_slots
        }
        missing = []
        for offset in range(1, cls.SLOT_LOOKAHEAD_DAYS + 1):
            day = today + timedelta(days=offset)
            day_iso = day.isoformat()
            for slot_time in cls.SLOT_TIMES:
                if (day_iso, slot_time) not in existing:
                    missing.append((day, slot_time))
        return missing


SLOT_TIMES = DoctorSlotSchedule.SLOT_TIMES
SLOT_TYPES = DoctorSlotSchedule.SLOT_TYPES
SLOT_STATUS_CYCLE = DoctorSlotSchedule.SLOT_STATUS_CYCLE
SLOT_LOOKAHEAD_DAYS = DoctorSlotSchedule.SLOT_LOOKAHEAD_DAYS
_missing_slot_entries = DoctorSlotSchedule._missing_slot_entries


class DatabaseSeeder:
    """Insert or update every seeded table in the MediLink database."""

    @staticmethod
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

    @staticmethod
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

    @staticmethod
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

    @staticmethod
    def seed_doctors(db=None, verbose=True):
        """Insert or update hospitals, doctors, profile content and upcoming slots."""
        owns_connection = db is None
        if owns_connection:
            db = Database()
        try:
            verified_hospitals = {item["name"]: item for item in TRAUMA_HOSPITALS}
            for old_name, new_name in HOSPITAL_RENAMES.items():
                old_row = db.fetch_one(
                    "SELECT id FROM hospitals WHERE name = %s", (old_name,)
                )
                if not old_row:
                    continue
                new_row = db.fetch_one(
                    "SELECT id FROM hospitals WHERE name = %s", (new_name,)
                )
                if new_row:
                    db.execute(
                        "UPDATE doctors SET hospital_id = %s WHERE hospital_id = %s",
                        (new_row["id"], old_row["id"]),
                    )
                    db.execute("DELETE FROM hospitals WHERE id = %s", (old_row["id"],))
                else:
                    db.execute(
                        "UPDATE hospitals SET name = %s WHERE id = %s",
                        (new_name, old_row["id"]),
                    )

            for name in DOCTOR_HOSPITAL_NAMES:
                item = verified_hospitals[name]
                db.execute(
                    "INSERT INTO hospitals "
                    "(name, facility_type, address, city, phone, specialty, latitude, "
                    "longitude, hours_badge, er_hours) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) AS new "
                    "ON DUPLICATE KEY UPDATE "
                    "facility_type = new.facility_type, address = new.address, "
                    "city = new.city, phone = new.phone, specialty = new.specialty, "
                    "latitude = new.latitude, longitude = new.longitude, "
                    "hours_badge = new.hours_badge, er_hours = new.er_hours",
                    (
                        name,
                        item["facility_type"],
                        item["address"],
                        item["city"],
                        item["phone"],
                        item["specialty"],
                        item["latitude"],
                        item["longitude"],
                        item["hours_badge"],
                        item["hours_badge"],
                    ),
                )

            doctor_columns = (
                "hospital_id, full_name, short_name, qualification, rating, "
                "review_count, experience_years, experience_label, nmc_reg_no, license_no, "
                "languages, bio, image_url, opd_fee_usd, opd_fee_npr, followup_fee_usd, "
                "followup_fee_npr, followup_days, clinic_department, "
                "clinic_phone_primary, clinic_phone_local, clinic_hours, available"
            )
            column_names = [column.strip() for column in doctor_columns.split(",")]
            update_columns = ", ".join(
                f"{column} = %s"
                for column in column_names[1:]
                if column not in ("rating", "review_count")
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
                    update_values = tuple(
                        value
                        for column, value in zip(column_names, values)
                        if column != "hospital_id"
                        and column not in ("rating", "review_count")
                    )
                    db.execute(
                        f"UPDATE doctors SET {update_columns} WHERE id = %s",
                        update_values + (doctor_id,),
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
                    specialty = db.fetch_one(
                        "SELECT id FROM specialties WHERE name = %s", (tag,)
                    )
                    if not specialty:
                        specialty_id = db.execute(
                            "INSERT INTO specialties (name) VALUES (%s)", (tag,)
                        )
                    else:
                        specialty_id = specialty["id"]
                    if not db.fetch_one(
                        "SELECT id FROM doctor_specialties "
                        "WHERE doctor_id = %s AND specialty_id = %s",
                        (doctor_id, specialty_id),
                    ):
                        db.execute(
                            "INSERT INTO doctor_specialties (doctor_id, specialty_id) "
                            "VALUES (%s, %s)",
                            (doctor_id, specialty_id),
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

                summary = db.fetch_one(
                    "SELECT COUNT(*) AS total, COALESCE(AVG(rating), 0) AS average "
                    "FROM doctor_reviews WHERE doctor_id = %s",
                    (doctor_id,),
                )
                db.execute(
                    "UPDATE doctors SET review_count = %s, rating = %s WHERE id = %s",
                    (
                        summary["total"],
                        round(float(summary["average"]), 1),
                        doctor_id,
                    ),
                )

                existing_slots = db.fetch_all(
                    "SELECT slot_date, slot_time FROM doctor_slots "
                    "WHERE doctor_id = %s AND slot_date >= %s",
                    (doctor_id, today),
                )
                slot_index = 0
                for day, slot_time in _missing_slot_entries(date.today(), existing_slots):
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

            department_orders = {}
            for department in _doctor_hospital_departments():
                hospital = db.fetch_one(
                    "SELECT id FROM hospitals WHERE name = %s",
                    (department["hospital"],),
                )
                if not hospital:
                    continue
                doctor_id = department["doctor"]
                if db.fetch_one(
                    "SELECT id FROM hospital_departments "
                    "WHERE hospital_id = %s AND name = %s AND doctor = %s",
                    (hospital["id"], department["name"], doctor_id),
                ):
                    continue
                if hospital["id"] not in department_orders:
                    row = db.fetch_one(
                        "SELECT COALESCE(MAX(item_order), 0) AS max_order "
                        "FROM hospital_departments WHERE hospital_id = %s",
                        (hospital["id"],),
                    )
                    department_orders[hospital["id"]] = int(row["max_order"]) + 1
                db.execute(
                    "INSERT INTO hospital_departments "
                    "(hospital_id, item_order, name, tags, doctor, role) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (
                        hospital["id"],
                        department_orders[hospital["id"]],
                        department["name"],
                        department["tags"],
                        department["doctor"],
                        department["role"],
                    ),
                )
                department_orders[hospital["id"]] += 1

            if verbose:
                print(
                    f"doctors: {len(DOCTORS)} available "
                    f"({added_doctors} added, {added_slots} slots added)"
                )
        finally:
            if owns_connection:
                db.close()

    @staticmethod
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

    @staticmethod
    def _sync_directory_hospital_children(db, hospital_id, item):
        db.execute("DELETE FROM hospital_services WHERE hospital_id = %s", (hospital_id,))
        db.execute("DELETE FROM hospital_departments WHERE hospital_id = %s", (hospital_id,))
        db.execute("DELETE FROM hospital_facilities WHERE hospital_id = %s", (hospital_id,))

        for order, entry in enumerate(item.get("services") or [], start=1):
            name = entry.get("name") if isinstance(entry, dict) else entry
            name = str(name or "").strip()[:200]
            if name:
                db.execute(
                    "INSERT INTO hospital_services (hospital_id, item_order, name) "
                    "VALUES (%s, %s, %s)",
                    (hospital_id, order, name),
                )

        for order, entry in enumerate(item.get("departments") or [], start=1):
            if isinstance(entry, dict):
                name = entry.get("name")
                tags = entry.get("tags") or ""
                doctor = entry.get("doctor") or ""
                role = entry.get("role") or ""
            else:
                name, tags, doctor, role = entry, "", "", ""
            if isinstance(tags, (list, tuple)):
                tags = ", ".join(str(tag) for tag in tags if tag)
            name = str(name or "").strip()[:200]
            if name:
                db.execute(
                    "INSERT INTO hospital_departments "
                    "(hospital_id, item_order, name, tags, doctor, role) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (
                        hospital_id,
                        order,
                        name,
                        str(tags).strip()[:255],
                        str(doctor).strip()[:160],
                        str(role).strip()[:160],
                    ),
                )

        for order, entry in enumerate(item.get("facilities") or [], start=1):
            if isinstance(entry, dict):
                name = entry.get("name")
                description = entry.get("desc") or entry.get("description") or ""
            else:
                name, description = entry, ""
            name = str(name or "").strip()[:200]
            if name:
                db.execute(
                    "INSERT INTO hospital_facilities "
                    "(hospital_id, item_order, name, description) "
                    "VALUES (%s, %s, %s, %s)",
                    (
                        hospital_id,
                        order,
                        name,
                        str(description).strip()[:500],
                    ),
                )

    @staticmethod
    def seed_directory_hospitals(db=None, verbose=True):
        """Insert or update the verified hospital listings in the hospitals table."""
        owns_connection = db is None
        if owns_connection:
            db = Database()
        try:
            for item in DIRECTORY_HOSPITALS:
                db.execute(
                    "INSERT INTO hospitals "
                    "(name, facility_type, address, city, phone, emergency_phone, overview, "
                    "specialty, latitude, longitude, hours_badge, opd_hours, er_hours, "
                    "entrance, tags) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) AS new "
                    "ON DUPLICATE KEY UPDATE "
                    "facility_type = new.facility_type, address = new.address, city = new.city, "
                    "phone = new.phone, emergency_phone = new.emergency_phone, "
                    "overview = new.overview, specialty = new.specialty, "
                    "latitude = new.latitude, longitude = new.longitude, "
                    "hours_badge = new.hours_badge, opd_hours = new.opd_hours, "
                    "er_hours = new.er_hours, entrance = new.entrance, tags = new.tags",
                    (
                        item["name"],
                        item["facility_type"],
                        item["address"],
                        item["city"],
                        item.get("phone"),
                        item.get("emergency_phone"),
                        item.get("overview"),
                        item.get("specialty"),
                        item.get("latitude"),
                        item.get("longitude"),
                        item.get("hours_badge"),
                        item.get("opd_hours"),
                        item.get("er_hours"),
                        item.get("entrance"),
                        item.get("tags"),
                    ),
                )
                hospital = db.fetch_one(
                    "SELECT id FROM hospitals WHERE name = %s", (item["name"],)
                )
                if not hospital:
                    raise RuntimeError(
                        f"directory hospital missing after upsert: {item['name']}"
                    )
                _sync_directory_hospital_children(db, hospital["id"], item)

            if verbose:
                print(f"synced {len(DIRECTORY_HOSPITALS)} directory hospitals")
        finally:
            if owns_connection:
                db.close()

    @staticmethod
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

    @staticmethod
    def _delete_missing_rows(db, table, column, names):
        placeholders = ", ".join(["%s"] * len(names))
        db.execute(
            f"DELETE FROM {table} WHERE {column} NOT IN ({placeholders})",
            tuple(names),
        )

    @staticmethod
    def _remove_non_sample_rows(db):
        """Delete seeded rows that are not part of the sample data."""
        _delete_missing_rows(db, "specialties", "name", list(SPECIALTIES))
        _delete_missing_rows(
            db, "doctors", "full_name", [doc["full_name"] for doc in DOCTORS]
        )
        _delete_missing_rows(
            db, "trauma_centers", "name", [item["name"] for item in TRAUMA_HOSPITALS]
        )

    @staticmethod
    def _remove_stale_hospital_duplicates(db):
        """Delete hospital rows duplicating a trauma center with no linked doctors."""
        db.execute(
            "DELETE h FROM hospitals h "
            "JOIN trauma_centers t ON t.name = h.name "
            "LEFT JOIN doctors d ON d.hospital_id = h.id "
            "WHERE d.id IS NULL"
        )

    @staticmethod
    def sync_seed_data(reset=False):
        """Insert or update the sample specialties, doctors and trauma centers.

        Rows that are not part of the sample data are removed only when reset is True.
        """
        db = Database()
        try:
            with db.transaction():
                if reset:
                    _remove_non_sample_rows(db)
                seed_specialties(db)
                seed_doctors(db, verbose=False)
                seed_trauma_centers(db, verbose=False)
                seed_directory_hospitals(db, verbose=False)
                _remove_stale_hospital_duplicates(db)
        finally:
            db.close()

    @staticmethod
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

    @staticmethod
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

    @staticmethod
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

    @staticmethod
    def seed_database(reset=False):
        """Create any missing tables, then insert or update the sample data."""
        Database.create_tables()
        sync_seed_data(reset=reset)
        seed_users()
        link_missing_patients()
        seed_emergency_contacts()
        seed_drug_interactions()
        seed_first_aid_guides()
        seed_health_history()

        print(
            f"Synced {len(DOCTORS)} doctors, {len(SPECIALTIES)} specialties and "
            f"{len(TRAUMA_HOSPITALS)} trauma centers."
        )

class SeedCli:
    """Command-line entry point for running the seed script."""

    @staticmethod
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


seed_users = DatabaseSeeder.seed_users
link_missing_patients = DatabaseSeeder.link_missing_patients
seed_emergency_contacts = DatabaseSeeder.seed_emergency_contacts
seed_doctors = DatabaseSeeder.seed_doctors
seed_trauma_centers = DatabaseSeeder.seed_trauma_centers
seed_directory_hospitals = DatabaseSeeder.seed_directory_hospitals
seed_specialties = DatabaseSeeder.seed_specialties
sync_seed_data = DatabaseSeeder.sync_seed_data
seed_first_aid_guides = DatabaseSeeder.seed_first_aid_guides
seed_drug_interactions = DatabaseSeeder.seed_drug_interactions
seed_health_history = DatabaseSeeder.seed_health_history
seed_database = DatabaseSeeder.seed_database
_sync_directory_hospital_children = DatabaseSeeder._sync_directory_hospital_children
_delete_missing_rows = DatabaseSeeder._delete_missing_rows
_remove_non_sample_rows = DatabaseSeeder._remove_non_sample_rows
_remove_stale_hospital_duplicates = DatabaseSeeder._remove_stale_hospital_duplicates
main = SeedCli.main


if __name__ == "__main__":
    main()
