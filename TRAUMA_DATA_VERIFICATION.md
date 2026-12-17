# Trauma Center Finder — Data Verification Report

Verification date: 2026-12-16

## Scope

This audit verified the 24 trauma facilities supplied in `TRAUMA_HOSPITALS` and cross-checked the legacy `trauma_centers` seed data. It checked facility existence, current name, address/location, telephone, coordinates, emergency availability, trauma capability, specialty wording, and whether a facility is genuinely a dedicated trauma center or a general hospital with emergency trauma care.

No facility is labelled `dedicated_trauma_center` unless it is an actual dedicated trauma center (currently only National Trauma Center). General hospitals with an emergency department are labelled `general_emergency_trauma`; hospitals with a verified specialist trauma service are `specialized_trauma_services`; specialist orthopedic and burn facilities are labelled accordingly.

## Totals

| Measure | Verified | Partially Verified | Unverified | Removed from supplied set | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Supplied 24 facilities investigated | 20 | 4 | 0 | 0 | 24 |
| Newly added facilities | 4 | 0 | 0 | 0 | 4 |
| Final active `trauma_centers` seed rows | 24 | 4 | 0 | — | 28 |

- **Facilities investigated:** 24 supplied facilities plus legacy/candidate checks; 28 active facilities are seeded.
- **Verified:** 24 active (20 supplied + 4 newly added).
- **Partially verified:** 4 active (Civil Service Hospital of Nepal, Bhaktapur Hospital, KMC Hospital - Duwakot, Khwopa Hospital).
- **Unverified active rows:** 0.
- **Removed from the supplied 24:** 0.
- **Newly added:** 4 (Kirtipur Hospital, Bhaktapur International Hospital, Lalitpur Metro City Hospital, Nepal Police Hospital).
- **Legacy seed cleanup:** 10 old seed names were retired on the next seed (7 replaced by canonical entries, 3 dropped); 2 legacy names overlap the canonical names and are updated in place. See “Legacy seed cleanup”.

Final distribution by city: Kathmandu 14, Lalitpur 7, Bhaktapur 7.

Final distribution by `trauma_capability`:

| Capability | Count |
| --- | ---: |
| `dedicated_trauma_center` | 1 |
| `specialized_trauma_services` | 9 |
| `general_emergency_trauma` | 14 |
| `orthopedic_trauma` | 2 |
| `burn_trauma` | 2 |
| `unverified` | 0 |

All 28 active rows have `hours_badge = "Open 24 hours"`, `emergency_available = true`, `emergency_24_7 = true`, and `last_verified = "2026-12-16"` based on the evidence listed below.

## Facility Verification Table

| Facility | Verification Status | Information Verified | Issues Found | Action |
| --- | --- | --- | --- | --- |
| National Trauma Center | Verified | Dedicated trauma center at Mahankal, Kathmandu; emergency 24/7; phone +977-01-5326863; official contact page and Google Maps listing; coordinates 27.7042973, 85.3133088. | Supplied specialty and coordinates refined; legacy seed row used outdated phone +977-1-4219608 and different coordinates/address. | Updated canonical name row in place, normalized phone, corrected coordinates/address, labelled `dedicated_trauma_center`. |
| Tribhuvan University Teaching Hospital (TUTH) | Verified | Maharajgunj, Kathmandu; official site lists +977-01-4512505 and 24/7 emergency; Emergency Medicine department open 24 hours/365 days; Orthopedics & Trauma Surgery, Neurosurgery, Plastic Surgery & Burns departments; coordinates 27.7349995, 85.3309597. | Legacy seed name “TU Teaching Hospital Emergency” and phone +977-1-4412303 were outdated/different; supplied coordinates needed refinement. | Replaced legacy row with canonical TUTH entry, updated phone/coords, labelled `specialized_trauma_services`. |
| Bir Hospital | Verified | Mahaboudha, Kathmandu; official site lists Emergency 24X7 line +977-01-5321988 and contact numbers 5321119/5321988/5322865; coordinates 27.7056125, 85.3137698. | Supplied phone +977 01-4221119 does not match the current official emergency line; legacy seed name “Bir Hospital Trauma Unit” and phone +977-1-4221988 were outdated. | Updated phone to current official emergency line, corrected coordinates/address, replaced legacy row under canonical name; `general_emergency_trauma`. |
| Grande International Hospital | Verified | Dhapasi, Kathmandu; official contact page lists +977-01-5159266 and 24-hour/7-day work hours; emergency with stand-by trauma team and critical care; coordinates 27.752876, 85.325889. | Supplied specialty mentioned “heli rescue”, which was not confirmed in current evidence; coordinates refined. | Kept hospital, changed specialty to verified emergency/stand-by trauma team wording, updated coordinates; `specialized_trauma_services`. |
| HAMS Hospital | Verified | Dhumbarahi, Kathmandu; official contact lists +977-01-4377404, 24-hour emergency & ambulance, neurosurgery and orthopedics/trauma doctors; Google Maps confirms 24 hours; coordinates 27.7333877, 85.3463387. | Supplied record was largely accurate; specialty wording tightened to match official services. | Retained and normalized phone/coordinates; labelled `specialized_trauma_services`. |
| Nepal Orthopaedic Hospital | Verified | Gokarneshwor-06, Jorpati, Kathmandu; official contact/services list +977-01-4911725 and 01-4911274, open 24 hours, emergency trauma assessment; coordinates 27.720166, 85.381191. | Supplied address lacked municipality/ward detail; supplied coordinates differed by roughly 0.2 km from the verified listing. | Expanded address, updated coordinates, retained `orthopedic_trauma`. |
| Civil Service Hospital of Nepal | Partially Verified | Min Bhawan, Kathmandu; 24-hour emergency line +977-01-4107000 corroborated by Google Maps, health directories and hospital listings; coordinates 27.6863031, 85.3388038. | Official website `csh.gov.np` reset/refused connection during audit, so emergency status/phone could not be read directly from the official site; coordinates refined. | Retained with updated address/coordinates, normalized phone, marked `partially_verified`; `general_emergency_trauma`. |
| Norvic International Hospital | Verified | Thapathali, Kathmandu; phone +977-01-5970032 corroborated by Google Maps, Apple Maps, official social page and directories; 24/7 emergency corroborated by official social/Google Maps; coordinates 27.68994, 85.3189355. | Official website is JavaScript-only and could not be read directly; coordinates slightly refined. | Retained, updated coordinates, marked `verified` from corroborating sources; `general_emergency_trauma`. |
| Kathmandu Medical College Teaching Hospital | Verified | Sinamangal, Kathmandu; official contact page lists +977-01-4576152 / 4597062 / 4569064 and site navigation states “Emergency 24x7”; Google Maps confirms open 24 hours; coordinates 27.6958593, 85.3533626. | Supplied phone +977 01-4598583 is still shown on Google Maps but is not the current number listed on official KMC contact page; supplied specialty claimed “700-bed”, which was not confirmed; coordinates refined. | Updated phone to official contact number, removed unverified bed count, updated coordinates; `general_emergency_trauma`. |
| Shree Birendra Hospital | Verified | Chhauni, Kathmandu; official Accident & Emergency page confirms 24-hour care, 24/7 emergency physicians, trauma management, FAST, dedicated OT and ambulance; official contact lists +977-01-4271940; coordinates 27.7112877, 85.2912673. | Supplied phone +977 01-4274019 appears on Google Maps but differs from official contact number; legacy seed name “Nepal Army Hospital” was generic/outdated. | Updated phone to official contact number, replaced legacy row under canonical name, retained `specialized_trauma_services`. |
| Nepal National Hospital | Verified | Kalanki, Kathmandu; official contact/services list +977-01-5225101, 24/7 emergency, 24/7 pharmacy, modular OT/ICU/NICU/PICU, orthopedics and surgery; Google Maps confirms open 24 hours; coordinates 27.6946762, 85.2819814. | Supplied specialty listed neurosurgery, which was not confirmed in current official evidence; coordinates refined. | Replaced specialty with verified services, updated coordinates; `general_emergency_trauma`. |
| Sushma Koirala Memorial Hospital | Verified | Salambutar, Shankharapur, Kathmandu; official site lists +977-01-4450826, 24/7 emergency and specialized burn/plastic/reconstructive surgery; Google Maps confirms open 24 hours; coordinates 27.7238475, 85.4532245. | Supplied address “Sankhu, Kathmandu” was less precise than official Salambutar, Shankharapur address; coordinates refined. | Corrected address and coordinates, retained `burn_trauma`. |
| Patan Hospital | Verified | Lagankhel, Lalitpur; official PAHS contact page lists Patan Hospital +977-01-5422278 / 5422266 and ambulance +977-9840255888; Emergency Medicine and Orthopedic Surgery & Trauma departments; Google Maps open 24 hours; coordinates 27.668302, 85.3205683. | Supplied phone +977 01-5522295 appears on Google Maps/directories as an emergency line but differs from the current official main contact; legacy seed name “Patan Hospital Emergency” was non-canonical; coordinates refined. | Updated phone to official main number, replaced legacy row under canonical name, updated coordinates; `specialized_trauma_services`. |
| B&B Hospital | Verified | Gwarko, Lalitpur; official site lists +977-01-5970999, “Emergency and Trauma Care”, “24/7 Emergency Medical Service”, critical care and surgical services; coordinates 27.6651235, 85.3295918. | Supplied specialty claimed orthopedic & spine trauma and neurosurgery specifics that were not confirmed in current official page; coordinates refined slightly. | Softened specialty to verified emergency/trauma/critical care/surgical wording, updated coordinates; `specialized_trauma_services`. |
| Nepal Mediciti Hospital | Verified | Bhaisepati, Lalitpur; official site/search listing confirms +977-01-4217766, 24/7 emergency, ICU and air/ground ambulance; official social page confirms 24/7 ambulance; Google Maps open 24 hours; coordinates 27.6619586, 85.3026612. | Official website is JavaScript-only during audit; supplied specialty listed “heli rescue” and specific multi-system trauma wording not fully confirmed; coordinates refined. | Replaced specialty with verified wording, updated coordinates; `general_emergency_trauma`. |
| KIST Medical College Teaching Hospital | Verified | Mahalaxmi Municipality, Ward No. 1, Lalitpur (Imadol area); official contact page lists +977-01-5201496 and hotlines, states “24/7 Open”, 24-hour emergency and ambulance; coordinates 27.6628241, 85.3347172. | Supplied address was only “Imadol, Lalitpur”; supplied specialty claimed burns/head & spine care not confirmed in current official evidence; legacy seed name/phone differed; coordinates refined. | Corrected address, removed unverified specialty claims, updated phone/coordinates, replaced legacy row; `general_emergency_trauma`. |
| Alka Hospital | Verified | Jawalakhel, Lalitpur; official site lists +977-01-5970795 / 5455555 / 5453333, 24/7 emergency, ICU, ambulance, neurosurgery and orthopedics; coordinates 27.674594, 85.315102. | Supplied values largely accurate; coordinates refined slightly; official site no longer needed to be changed beyond precision. | Retained with normalized phone/updated coordinates; `general_emergency_trauma`. |
| Star Hospital | Verified | Sanepa Height-2, Ring Road, Lalitpur; official site describes 100-bed multi-specialty hospital and 24-hour emergency services; official Instagram/Google Maps list +977-01-5450198 and 24/7 emergency/ambulance; coordinates 27.6811965, 85.3028007. | Supplied address was generic “Sanepa, Lalitpur”; supplied specialty claimed modular OTs/ICU not confirmed in current evidence; official website content is JavaScript/social reliant; coordinates refined. | Expanded address, replaced specialty with verified wording, updated coordinates; `general_emergency_trauma`. |
| Bhaktapur Hospital | Partially Verified | Dudhpati, Bhaktapur; phone +977-01-6610798; 24-hour emergency, laboratory, X-ray and pharmacy services corroborated by Bhaktapur.com (updated 2026-11-16) and Google Maps; coordinates 27.6719188, 85.4220317. | Official website `bhaktapurhospital.gov.np` returned blank/unavailable during audit; legacy seed row had no phone, vague address “Bhaktapur 44800” and coordinates roughly 0.6 km off; coordinates refined. | Retained and updated in place, corrected phone/address/coordinates, marked `partially_verified`; `general_emergency_trauma`. |
| Madhyapur Hospital | Verified | Madhyapur Thimi, Bhaktapur; official contact page lists +977-01-5093372 (emergency +977-01-5093388) and 24-hour emergency; official site lists ICU, neurosurgery and orthopedics; Google Maps open 24 hours; coordinates 27.6723706, 85.3879631. | Supplied coordinates refined slightly; address expanded to municipality name; official site directions pin is very close to final coordinates. | Updated coordinates/address; `general_emergency_trauma`. |
| Dr. Iwamura Memorial Hospital | Verified | Sallaghari, Bhaktapur; official contact page lists 24-hour emergency +977-01-6612695 and ambulance numbers, orthopedic super-specialty clinic, ICU/CCU; orthopedic/trauma role corroborated by BhaktapurDRS; Google Maps open 24 hours; coordinates 27.6725807, 85.4119034. | Supplied coordinates refined slightly; official website map embed differs from Google Maps place point by about 45 m; specialty wording tightened to verified services. | Updated coordinates/specialty to verified wording; `orthopedic_trauma`. |
| Nepal Korea Friendship Municipality Hospital | Verified | Madhyapur Thimi-5, Bhaktapur; official contact lists +977-01-6633442 / 6633439; official 24-hour services page confirms emergency, emergency major/minor orthopedic & general surgery, ICU, blood bank, radiology, laboratory, pharmacy and ambulance; Google Maps open 24 hours; coordinates 27.6786129, 85.3837607. | Supplied address lacked ward number; supplied coordinates were about 0.29 km off the verified Google Maps/OSM hospital location; official website map embed differs by about 0.27 km from Google place point. | Corrected address and coordinates using Google Maps place/OSM; `general_emergency_trauma`; exact entrance pin listed for optional manual confirmation. |
| KMC Hospital - Duwakot | Partially Verified | Duwakot, Changunarayan, Bhaktapur; phone +977-01-6618007; everyday open 24 hours corroborated by Google Maps, Yandex and Bhaktapur.com; coordinates 27.6842668, 85.4110059. | Bhaktapur.com lists alternate phone numbers 01-6616568 / 6616567 / 6616781 / 6616782; official KMC main website does not list Duwakot campus; supplied coordinates were about 0.47 km from Google Maps place location. | Kept +977-01-6618007 (matches Google/Yandex/supplied), corrected coordinates/address, marked `partially_verified`; `general_emergency_trauma`; phone/source conflict flagged for manual confirmation. |
| Khwopa Hospital | Partially Verified | Chyamasingh-9, Bhaktapur; phone +977-01-6610317; everyday open 24 hours and 24/7 emergency casualty corroborated by Bhaktapur.com, BhaktapurDRS and official Facebook; supplied coordinates 27.673737, 85.438984 match Google search center within ~15 m and reverse-geocode to Chyamasingh Nala Road, Bhaktapur-09. | Supplied address was only “Bhaktapur, Bhaktapur”; official hospital site `khwopahospital.com` returned HTTP 500 during audit; secondary map embeds show conflicting pins roughly 0.1–0.4 km away; supplied specialty claimed orthopedics, which was not confirmed; exact building pin approximate. | Corrected address, removed unverified orthopedic claim, retained supplied coordinates with `partially_verified` flag and manual pin confirmation note; `general_emergency_trauma`. |
| Kirtipur Hospital | Verified | Kirtipur Ward No. 2, Dev Dhoka, Kathmandu; official contact page lists +977-01-4331390 / 4330660 / 4332160, 24/7 emergency, burn care and plastic surgery, national burn referral center, emergency treatment for trauma and burns; coordinates 27.6825156, 85.273287. | Legacy seed row was “Kirtipur Hospital Trauma Unit” with outdated name, address, phone +977-1-4331030 and coordinates. | Added canonical Kirtipur Hospital entry; legacy row removed by seed; labelled `burn_trauma`. |
| Bhaktapur International Hospital | Verified | Kaushaltar, Bhaktapur; current official site confirms 24/7 emergency care, Orthopedics & Trauma Care department, phone +977-01-6637171; Google Maps place “Bhaktapur International Hospital, Madhyapur Thimi” confirms phone, open 24 hours and coordinates 27.6746139, 85.3664214. | Bhaktapur.com old directory listing has a different old domain (`bihospital.com.np`), alternate phone 6637271 and different map embed coordinates; directory entry appears outdated compared with current official site and Google Maps place. | Added using current official site and Google Maps place; old directory discrepancy documented below. |
| Lalitpur Metro City Hospital | Verified | Kusunti Height, Damodar Marg, Ward No. 13, Lalitpur 44700; official contact page lists emergency 24/7 +977-01-5407172 and departments Emergency & Trauma, ICU, Surgery (OT), Orthopedics; Google Maps confirms open 24 hours and coordinates 27.6634769, 85.3147745. | None found beyond missing legacy seed coverage; new entry was not in the old seed. | Added as new verified facility; `specialized_trauma_services`. |
| Nepal Police Hospital | Verified | Maharajgunj, Kathmandu; official Emergency department page confirms 24-hour emergency, triage & trauma care, resuscitation, emergency lab/radiology and ambulance; official Orthopedic & Traumatology department page confirms musculoskeletal trauma and trauma services; phone +977-01-4412430; coordinates 27.7307478, 85.3231066. | Legacy seed row was named “Police Hospital”, had phone +977-1-4412434, coordinates 27.742, 85.333 and no trauma capability; official site embed center differs slightly from Google Maps place point but identifies the same place. | Added canonical Nepal Police Hospital entry using official site/Google Maps; legacy row removed by seed; `specialized_trauma_services`. |

## Legacy Seed Cleanup

The previous seed had 12 `trauma_centers` rows using generic names and unverified Level labels. On seeding, legacy names not in the verified dataset are deleted before the 28 canonical rows are upserted. Existing canonical rows with matching names (National Trauma Center, Bhaktapur Hospital) are updated in place, preserving their IDs. Non-legacy custom rows already in `trauma_centers` are preserved by normal `seed_trauma_centers()` / `sync_seed_data(reset=False)`; `--reset` retains its existing documented behavior of removing non-sample rows.

| Legacy seed name | Disposition | Replacement / reason |
| --- | --- | --- |
| National Trauma Center | Updated in place | Canonical entry updated with verified phone, address, coordinates and capability. |
| Kirtipur Hospital Trauma Unit | Removed/replaced | Replaced by canonical **Kirtipur Hospital**. |
| Bir Hospital Trauma Unit | Removed/replaced | Replaced by canonical **Bir Hospital**. |
| TU Teaching Hospital Emergency | Removed/replaced | Replaced by canonical **Tribhuvan University Teaching Hospital (TUTH)**. |
| Patan Hospital Emergency | Removed/replaced | Replaced by canonical **Patan Hospital**. |
| Civil Service Hospital | Removed/replaced | Replaced by canonical **Civil Service Hospital of Nepal**. |
| Bhaktapur Hospital | Updated in place | Same name; phone/address/coordinates updated. |
| Nepal Medical College | Removed | Official site confirms Emergency +977-01-4911008 at Attarkhel, Gokarneshwor-8, but 24/7 availability could not be confirmed from accessible evidence; coordinates conflicted between official embed and OSM; not included in the verified dataset. |
| KIST Medical College | Removed/replaced | Replaced by canonical **KIST Medical College Teaching Hospital**. |
| Dhulikhel Hospital | Removed | Outside the Kathmandu/Lalitpur/Bhaktapur scope (Dhulikhel, Kavre). |
| Nepal Army Hospital | Removed/replaced | Outdated/generic legacy name; replaced by canonical **Shree Birendra Hospital**. |
| Police Hospital | Removed/replaced | Replaced by canonical **Nepal Police Hospital**. |

## Sources Used

- Official hospital and health-system websites/department pages (primary evidence for name, address, phone, services, emergency hours).
- Government hospital, trauma center, army and police websites (National Trauma Center, Bir Hospital, Shree Birendra Hospital, Nepal Police Hospital).
- Google Maps business/place listings for coordinates, phone confirmation, open-24-hours status and place identity, especially where official sites were JavaScript-only or unavailable.
- Official hospital Facebook/Instagram pages where websites were JavaScript-only or inaccessible.
- Bhaktapur.com directory and BhaktapurDRS as secondary corroboration for Bhaktapur facilities; discrepancies are explicitly recorded rather than silently accepted.
- OpenStreetMap/Photon and reverse-geocoding for coordinate cross-checks.
- Apple Maps, Yandex Maps and health directories (drhealthnepal, HIP, hospitalnepal, RamroDoctor) only as secondary corroboration when official sites were unreachable or conflicting.

### Per-facility source URLs

1. National Trauma Center — https://nationaltraumacenter.gov.np/en/contact
2. Tribhuvan University Teaching Hospital (TUTH) — https://tuth.org.np/ ; https://tuth.org.np/department-of-emergency-medicine/
3. Bir Hospital — https://www.birhospital.gov.np/en/
4. Grande International Hospital — https://www.grandehospital.com/en/contact-us
5. HAMS Hospital — https://hamshospital.com/contact/
6. Nepal Orthopaedic Hospital — https://noh.com.np/services/emergency-services
7. Civil Service Hospital of Nepal — https://csh.gov.np/ (official site unreachable during audit; corroborated via Google Maps and health directories)
8. Norvic International Hospital — https://www.norvichospital.com/
9. Kathmandu Medical College Teaching Hospital — https://kmc.edu.np/contact/
10. Shree Birendra Hospital — https://birendrahospital.nepalarmy.mil.np/page/emergency ; https://birendrahospital.nepalarmy.mil.np/contact
11. Nepal National Hospital — https://nepalnationalhospital.com.np/contact/
12. Sushma Koirala Memorial Hospital — https://skmh.org.np/
13. Patan Hospital — https://web.pahs.edu.np/contact-us/
14. B&B Hospital — https://www.bbhospital.com.np/
15. Nepal Mediciti Hospital — https://www.nepalmediciti.com/
16. KIST Medical College Teaching Hospital — https://www.kistmcth.edu.np/contact-us
17. Alka Hospital — https://www.alkahospital.com/
18. Star Hospital — https://www.starhospitallimited.com/
19. Bhaktapur Hospital — https://www.bhaktapurhospital.gov.np/ (blank/unavailable during audit) ; https://www.bhaktapur.com/ directory listing
20. Madhyapur Hospital — https://madhyapurhospital.com.np/
21. Dr. Iwamura Memorial Hospital — https://www.iwamurahospital.com/contact-us/
22. Nepal Korea Friendship Municipality Hospital — https://nkfmh.org.np/services/24-hours-services/
23. KMC Hospital - Duwakot — https://www.bhaktapur.com/directory/kmc-hospital/
24. Khwopa Hospital — https://www.bhaktapur.com/directory/khwopa-hospital/ (official site khwopahospital.com returned HTTP 500)
25. Kirtipur Hospital — https://kirtipurhospital.org.np/contact
26. Bhaktapur International Hospital — https://bhaktapurinternationalhospital.com/
27. Lalitpur Metro City Hospital — https://lmch.com.np/contact
28. Nepal Police Hospital — https://nph.nepalpolice.gov.np/departments/emergency/ ; https://nph.nepalpolice.gov.np/departments/orthopedic-traumatology/

Additional verification/reference URLs:

- Nepal Police emergency contacts listing (phone 4412430): https://nph.nepalpolice.gov.np/service/
- BhaktapurDRS / Bhaktapur.com directory entries used for secondary corroboration of Bhaktapur facilities.
- Removed legacy candidate Nepal Medical College: https://www.nmcth.edu/

## Information Requiring Manual Confirmation

These items do not invalidate the seeded rows, but should be confirmed directly with the facility or official website before relying on them for critical routing/contact decisions:

1. **Khwopa Hospital exact building/entrance coordinates** — supplied point matches Google search center and Chyamasingh Nala Road reverse geocode, but Bhaktapur.com and 360nepal listings show pins roughly 0.1–0.4 km away. Address and phone are corroborated; exact pin is approximate (`partially_verified`).
2. **KMC Hospital - Duwakot phone numbers and campus listing** — +977-01-6618007 matches Google/Yandex/supplied, while Bhaktapur.com lists alternate lines 01-6616568 / 6616567 / 6616781 / 6616782. Official KMC main site does not list this campus; confirm current active emergency line (`partially_verified`).
3. **Civil Service Hospital of Nepal official emergency verification** — official site `csh.gov.np` refused/reset connections during audit. 24/7 emergency line +977-01-4107000 is corroborated by Google Maps and multiple directories, but official-site confirmation is still desirable (`partially_verified`).
4. **Bhaktapur Hospital 24-hour service confirmation** — official site returned blank/unavailable; 24-hour emergency, lab and pharmacy services are corroborated by an updated Bhaktapur.com listing (2026-11-16) and Google Maps (`partially_verified`).
5. **Bhaktapur International Hospital directory discrepancy** — current official site and Google Maps place agree on Kaushaltar, phone 01-6637171 and coordinates 27.6746139, 85.3664214; an older Bhaktapur.com directory entry has a different old domain, alternate phone 6637271 and different map embed. Confirm the current physical entrance pin if precise navigation is needed.
6. **Nepal Korea Friendship Municipality Hospital exact pin** — final coordinates use Google Maps place/OSM point (27.6786129, 85.3837607); the official website map embed center differs by about 0.27 km. Address/phone/24-hour services are officially confirmed; verify entrance pin if needed.
7. **JavaScript-only official websites** — Norvic International Hospital, Nepal Mediciti Hospital, Star Hospital and some other official sites could not be read directly by the audit fetch. Their phones, 24-hour emergency status and services were corroborated via official social pages, Google Maps and secondary listings; direct website confirmation is recommended if a stricter first-party citation is required.
8. **General coordinate precision** — coordinates for many facilities were refined to Google Maps place points; entrance-level accuracy can vary by tens of metres. Use the in-app map’s “Start Navigation” link as a guide and confirm with the facility for exact entrance/gate location.

## Implementation Notes

- The dataset is stored in `seed.py` as `TRAUMA_HOSPITALS` with all required fields: `name`, `facility_type`, `address`, `city`, `phone`, `specialty`, `latitude`, `longitude`, `hours_badge`, `trauma_capability`, `emergency_available`, `emergency_24_7`, `verification_status`, `source_url`, `last_verified`.
- The existing `trauma_level` column is retained for backward compatibility and stores the human-readable capability label; the raw enum is stored in `trauma_capability`.
- `Database.ensure_trauma_centers_schema()` upgrades an existing legacy `trauma_centers` table in place at seed/startup sync, so existing databases do not lose IDs or break the Trauma Center Finder.
- The seed uses parameterized SQL only, performs an idempotent upsert keyed by unique `name`, removes known retired legacy seed names, and leaves unrelated hospitals/pharmacies and non-legacy custom trauma rows untouched during normal seeding.
- No other hospital, clinic, pharmacy or facility records were modified by this audit.
