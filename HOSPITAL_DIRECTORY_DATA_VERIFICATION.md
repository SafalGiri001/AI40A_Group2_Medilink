# Non-Trauma Hospital Directory — Data Verification Report

Verification date: 2026-12-21

## Scope

This report covers the **26 non-trauma hospital entries** in
`seed.DIRECTORY_HOSPITALS` (`seed.py`), which `seed_directory_hospitals()` upserts
into the `hospitals` table and syncs into the normalized `hospital_services`,
`hospital_departments` and `hospital_facilities` child tables.

Related datasets:

- The 28 emergency/trauma facilities in `seed.TRAUMA_HOSPITALS` are covered by
  [TRAUMA_DATA_VERIFICATION.md](TRAUMA_DATA_VERIFICATION.md) and are seeded into
  `trauma_centers`. The directory and trauma name sets are disjoint (tested).
- The 58 pharmacy rows seeded by `Database._seed_hospitals()` are outside this
  directory report.
- Patient-entered data and provider reviews are outside this report.

## Verification Status

| Check | Result |
| --- | --- |
| Directory row count and unique names | Pass — 26 rows, 26 unique names |
| No duplicate names with `TRAUMA_HOSPITALS` | Pass — 0 overlap |
| `facility_type` is `hospital` | Pass — 26/26 |
| City is Kathmandu, Lalitpur or Bhaktapur | Pass — 16 / 6 / 4 |
| Phone format starts with `+977` | Pass — 26/26 |
| Latitude within 27.55–27.8 | Pass — 26/26 |
| Longitude within 85.2–85.5 | Pass — 26/26 |
| Required descriptive fields populated | Pass — address, overview, hours badge, OPD hours and facilities present on all 26 |
| Services / departments / facilities child rows | Pass — 156 services, 8 departments, 78 facilities |
| Seed upsert and child-sync tests | Pass — `tests/test_hospital_directory.py` |
| Per-row external source URL and `last_verified` date | **Not recorded in the repository** |
| Independent first-party source re-confirmation | **Not performed in this pass — manual confirmation still required** |

**Important limitation:** unlike `TRAUMA_HOSPITALS`, the directory dataset does
not store `verification_status`, `source_url` or `last_verified` fields, and the
`hospitals` table has no columns for them. This report therefore records the
checks that were actually performed and must not be read as a claim that every
phone number, opening time or coordinate was re-confirmed against an official
hospital website on 2026-12-21. Treat the directory as internally checked
directory data that still needs first-party confirmation before critical use.

## Directory Inventory (26 Entries)

| # | Facility | City | Address | Phone | Emergency phone | Coordinates | Tags |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 1 | Bhaktapur Cancer Hospital | Bhaktapur | Dudhpati, Bhaktapur | +977-01-6611532 | — | 27.6715, 85.4243 | hospital, specialty |
| 2 | Nagarik Community Teaching Hospital | Bhaktapur | Gatthaghar, Bhaktapur | +977-01-6637700 | — | 27.6735853, 85.3749053 | hospital, general |
| 3 | Shahid Dharmabhakta National Transplant Center | Bhaktapur | Dudhpati, Bhaktapur | +977-01-6614709 | — | 27.6726092, 85.4175418 | hospital, specialty |
| 4 | Siddhi Memorial Hospital | Bhaktapur | Bhimsensthan, Bhaktapur | +977-01-5971442 | — | 27.67154, 85.43218 | hospital, specialty |
| 5 | Kanti Children's Hospital | Kathmandu | Maharajgunj, Kathmandu | +977-01-4531557 | +977-01-4531832 | 27.73472, 85.32861 | hospital, specialty |
| 6 | Kathmandu Model Hospital | Kathmandu | Pradarshani Marg, Bagbazaar, Kathmandu | +977-01-5340805 | — | 27.7026832, 85.3201142 | hospital, general |
| 7 | Manmohan Memorial Medical College & Teaching Hospital | Kathmandu | Swoyambhu-15, Kathmandu | +977-01-5970594 | +977-01-5970594 | 27.71645, 85.29012 | hospital, general |
| 8 | Nepal Eye Hospital | Kathmandu | Tripureshwor, Kathmandu | +977-01-5350691 | — | 27.6929907, 85.3136986 | hospital, specialty |
| 9 | Om Hospital & Research Centre | Kathmandu | Chabahil, Kathmandu | +977-01-4566178 | +977-01-4580000 | 27.7213271, 85.3447372 | hospital, general |
| 10 | Paropakar Maternity & Women's Hospital | Kathmandu | Thapathali, Kathmandu | +977-01-5353276 | — | 27.6893461, 85.318916 | hospital, specialty |
| 11 | Shahid Gangalal National Heart Centre | Kathmandu | Bansbari, Kathmandu | +977-01-4371322 | — | 27.7459689, 85.3438355 | hospital, specialty |
| 12 | Sukraraj Tropical & Infectious Disease Hospital | Kathmandu | Teku, Kathmandu | +977-01-4253396 | — | 27.6947951, 85.3064867 | hospital, specialty |
| 13 | Tilganga Institute of Ophthalmology | Kathmandu | Gaushala, Kathmandu | +977-01-5970048 | — | 27.7053593, 85.350669 | hospital, specialty |
| 14 | Vayodha Hospital | Kathmandu | Balkhu, Kathmandu | +977-01-5385013 | — | 27.6842983, 85.2983088 | hospital, general |
| 15 | Anandaban Hospital | Lalitpur | Lele, Lalitpur | +977-01-6218398 | — | 27.5769255, 85.3153082 | hospital, specialty |
| 16 | Mental Hospital Lagankhel | Lalitpur | Lagankhel, Lalitpur | +977-01-5521333 | — | 27.6679618, 85.3224063 | hospital, specialty |
| 17 | MIDAT Hospital | Lalitpur | Lagankhel-06, Lalitpur | +977-01-5447370 | — | 27.6668139, 85.3248909 | hospital, general |
| 18 | Nepal Cancer Hospital & Research Centre | Lalitpur | Harisiddhi, Lalitpur | +977-01-5971666 | — | 27.6434652, 85.3388989 | hospital, specialty |
| 19 | Sumeru Hospital | Lalitpur | Dhapakhel, Lalitpur | +977-01-5275377 | — | 27.6448192, 85.3257508 | hospital, general |
| 20 | Ayurveda Hospital Naradevi | Kathmandu | Naradevi, Kathmandu | +977-01-5356883 | — | 27.70764, 85.30691 | hospital, specialty |
| 21 | Blue Cross Hospital | Kathmandu | Tripura Marg, Tripureshwor, Kathmandu | +977-01-5319227 | — | 27.693815, 85.315178 | hospital, general |
| 22 | Chirayu National Hospital & Medical Institute | Kathmandu | Basundhara-03, Ring Road, Kathmandu | +977-01-5905888 | — | 27.741439, 85.334001 | hospital, general |
| 23 | Green City Hospital | Kathmandu | Basundhara, Kathmandu | +977-01-4981133 | — | 27.737187, 85.320762 | hospital, general |
| 24 | Helping Hands Community Hospital | Kathmandu | Chabahil, Kathmandu | +977-01-4573518 | — | 27.719839, 85.345736 | hospital, general |
| 25 | Bajrabarahi Chapagaun Hospital | Lalitpur | Chapagaun, Godawari Municipality-11, Lalitpur | +977-01-5574035 | — | 27.603989, 85.325077 | hospital, general |
| 26 | Manmohan Memorial Community Hospital | Kathmandu | Dakchhinkali Road, Pharping, Kathmandu | +977-01-4710033 | — | 27.610063, 85.268188 | hospital, general |

## Hours and Service Summary

| # | Facility | OPD hours | ER hours | Services | Departments | Facilities |
| ---: | --- | --- | --- | ---: | ---: | ---: |
| 1 | Bhaktapur Cancer Hospital | Mon-Fri, 8:30 AM - 4:00 PM; closed Sat-Sun | Open 24 hours | 6 | 2 | 3 |
| 2 | Nagarik Community Teaching Hospital | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 3 | Shahid Dharmabhakta National Transplant Center | Sun-Fri, 9:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 2 | 3 |
| 4 | Siddhi Memorial Hospital | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 5 | Kanti Children's Hospital | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 6 | Kathmandu Model Hospital | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 7 | Manmohan Memorial Medical College & Teaching Hospital | Sun-Fri, 8:00 AM - 6:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 8 | Nepal Eye Hospital | Sun-Fri, 9:00 AM - 3:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 9 | Om Hospital & Research Centre | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 10 | Paropakar Maternity & Women's Hospital | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 11 | Shahid Gangalal National Heart Centre | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 12 | Sukraraj Tropical & Infectious Disease Hospital | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 2 | 3 |
| 13 | Tilganga Institute of Ophthalmology | Sun-Fri, 8:00 AM - 7:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 14 | Vayodha Hospital | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 15 | Anandaban Hospital | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | — | 6 | 0 | 3 |
| 16 | Mental Hospital Lagankhel | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 17 | MIDAT Hospital | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 18 | Nepal Cancer Hospital & Research Centre | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 19 | Sumeru Hospital | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 2 | 3 |
| 20 | Ayurveda Hospital Naradevi | Sun-Fri, 10:00 AM - 5:00 PM; closed Sat | — | 6 | 0 | 3 |
| 21 | Blue Cross Hospital | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 22 | Chirayu National Hospital & Medical Institute | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 23 | Green City Hospital | Mon-Fri, 7:00 AM - 8:00 PM; Sat-Sun, 10:00 AM - 5:00 PM | Open 24 hours | 6 | 0 | 3 |
| 24 | Helping Hands Community Hospital | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 25 | Bajrabarahi Chapagaun Hospital | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | Open 24 hours | 6 | 0 | 3 |
| 26 | Manmohan Memorial Community Hospital | Sun-Fri, 8:00 AM - 5:00 PM; closed Sat | — | 6 | 0 | 3 |

## Checks Captured by Automated Tests

`tests/test_hospital_directory.py` asserts:

- Exactly 26 directory hospitals with the expected name set.
- Valid city, phone prefix, coordinates, overview, hours, services and
  facilities for every entry.
- Spot-checked values for Bhaktapur Cancer Hospital, Tilganga Institute of
  Ophthalmology, Nepal Eye Hospital, Shahid Dharmabhakta National Transplant
  Center, Nepal Cancer Hospital & Research Centre, Anandaban Hospital, Om
  Hospital & Research Centre, Ayurveda Hospital Naradevi, Green City Hospital
  and Bajrabarahi Chapagaun Hospital.
- The directory does not duplicate any trauma dataset row.
- `seed_directory_hospitals()` performs parameterized upserts of the 15 base
  columns and writes the normalized child tables without legacy JSON columns.

## Issues and Manual Confirmation Items

1. **No stored source URLs or verification dates.** The directory entries do
   not include the `verification_status`, `source_url` or `last_verified`
   metadata used by the trauma dataset. Before presenting these rows as
   externally verified, add source metadata to the dataset/schema and record a
   first-party confirmation date for each facility.
2. **Three entries have no ER hours:** Anandaban Hospital, Ayurveda Hospital
   Naradevi and Manmohan Memorial Community Hospital. Confirm whether they
   provide emergency care and whether the OPD hours are current.
3. **Emergency phone coverage is limited.** Only Kanti Children's Hospital,
   Manmohan Memorial Medical College & Teaching Hospital and Om Hospital &
   Research Centre include a separate `emergency_phone`; the other 23 rows show
   one main contact number. Confirm emergency lines before relying on a listing
   for urgent care.
4. **General entries intentionally omit `specialty`.** All 13 `hospital, general`
   rows have `specialty = None`, while the 13 `hospital, specialty` rows have
   descriptive specialty text. Confirm this classification remains appropriate
   when records are edited.
5. **Coordinates are approximate.** Values fall inside the Kathmandu Valley
   bounds and are suitable for map display, but exact building/entrance pins
   have not been individually confirmed.
6. **Opening hours can vary.** OPD/ER strings do not model public holidays,
   temporary closures or department-specific schedules. Display them as
   indicative and confirm by phone for time-critical visits.
7. **Upsert does not remove renamed rows.** Normal `seed_directory_hospitals()`
   inserts or updates by name; it does not delete old directory rows that were
   renamed. Use a deliberate cleanup/reset when changing facility names.

## Evidence in the Repository

- Dataset and seeder: `seed.py` (`DIRECTORY_HOSPITALS`,
  `seed_directory_hospitals()`, `_sync_directory_hospital_children()`).
- Tests: `tests/test_hospital_directory.py`.
- Rendering/model consumers: `app/models/facility_model.py`,
  `app/models/hospital_model.py` and the hospital directory templates.
- Trauma-only verification: [TRAUMA_DATA_VERIFICATION.md](TRAUMA_DATA_VERIFICATION.md).
