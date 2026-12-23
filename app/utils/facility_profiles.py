"""Build display-ready profile details for seeded healthcare facilities."""

import re


def _location_text(address, city):
    address = (address or "").strip()
    city = (city or "").strip()
    if not city or city.lower() in address.lower():
        return address or city or "Nepal"
    if not address:
        return city
    return f"{address}, {city}"


def _hours_phrase(hours_badge):
    text = re.sub(r"^open\s+", "", (hours_badge or "").strip(), flags=re.I)
    return text


def _unique_items(items):
    seen = set()
    result = []
    for item in items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def build_pharmacy_profile(name, address, city, specialty, hours_badge):
    """Return profile fields derived from a pharmacy listing's known details."""
    focus = (specialty or "Prescription medicines and health supplies").strip()
    focus_lower = focus.lower()
    hours_text = (hours_badge or "").strip()
    hours_phrase = _hours_phrase(hours_text)
    location = _location_text(address, city)

    services = []
    if "prescription" in focus_lower or "pharmacy" in focus_lower:
        services.append("Prescription medicines")
    for keyword, label in (
        ("health supplies", "Health supplies"),
        ("medical equipment", "Medical equipment"),
        ("medical supplies", "Medical supplies"),
        ("daily essentials", "Daily essentials"),
        ("online delivery", "Online ordering & delivery"),
        ("delivery", "Home delivery"),
        ("diagnostic", "Diagnostic support"),
        ("health checks", "Basic health checks"),
        ("dermatology", "Dermatology & skin care"),
        ("skin care", "Skin care products"),
        ("baby", "Baby care products"),
        ("vaccin", "Vaccination support"),
        ("specialty drugs", "Specialty medicines"),
        ("wellness", "Wellness products"),
    ):
        if keyword in focus_lower:
            services.append(label)
    services.extend(["Over-the-counter medicines", "Pharmacist counselling"])
    services = _unique_items(services)

    facilities = [
        {
            "name": "Prescription counter",
            "desc": "Prescription medicines checked and dispensed with dosage guidance",
        },
        {
            "name": "Over-the-counter section",
            "desc": "Everyday remedies, vitamins and wellness products",
        },
        {
            "name": "Pharmacist support",
            "desc": "Medication counselling, refill checks and safe-use advice",
        },
    ]
    if "24" in hours_text:
        facilities.insert(
            0,
            {
                "name": "24-hour access",
                "desc": "Medicine counter available around the clock",
            },
        )
    if "delivery" in focus_lower or "online" in focus_lower:
        facilities.append(
            {
                "name": "Home delivery",
                "desc": "Phone or online medicine delivery where available",
            }
        )
    if "diagnostic" in focus_lower or "health checks" in focus_lower:
        facilities.append(
            {
                "name": "Basic health checks",
                "desc": "Blood pressure, glucose and other quick checks",
            }
        )

    departments = [
        {
            "name": "Prescription & dispensing",
            "tags": "Prescription review · Dosage guidance",
            "doctor": "Pharmacist on duty",
            "role": "Community Pharmacy",
        },
        {
            "name": focus,
            "tags": "In-store support · Health essentials",
            "doctor": "Pharmacy team",
            "role": "Pharmacy Services",
        },
    ]

    if hours_phrase:
        hours_sentence = f"It is open {hours_phrase}."
    else:
        hours_sentence = "Opening hours are not confirmed."
    overview = (
        f"{name} is a pharmacy in {location}, providing {focus_lower}. "
        f"{hours_sentence} The pharmacy offers {', '.join(services[:-1]).lower()} "
        "and pharmacist support for safe medicine use."
    )

    return {
        "overview": overview,
        "opd_hours": hours_text or "Hours not confirmed",
        "er_hours": "Not applicable (pharmacy)",
        "tags": f"Pharmacy · {focus}"[:255],
        "services": services,
        "departments": departments,
        "facilities": facilities,
    }
