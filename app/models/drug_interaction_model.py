import re

from app.models.base_model import BaseModel
from app.models.database import Database

SEVERITY_LABELS = {
    "high": "High risk",
    "moderate": "Warning",
    "low": "Advisory",
}
SEVERITY_ORDER = {"high": 0, "moderate": 1, "low": 2}

FORM_WORDS = {
    "tab",
    "tablet",
    "tablets",
    "cap",
    "capsule",
    "capsules",
    "syrup",
    "suspension",
    "injection",
    "inj",
    "sachet",
    "powder",
    "drops",
    "oral",
    "solution",
    "cream",
    "ointment",
    "xr",
    "sr",
    "er",
    "cr",
    "ec",
    "dr",
}
UNIT_WORDS = {"mg", "mcg", "ug", "g", "gm", "gram", "grams", "ml", "iu", "unit", "units", "%"}

DRUG_ALIASES = {
    "acetaminophen": "paracetamol",
    "tylenol": "paracetamol",
    "calpol": "paracetamol",
    "crocin": "paracetamol",
    "dolo": "paracetamol",
    "panadol": "paracetamol",
    "brufen": "ibuprofen",
    "advil": "ibuprofen",
    "motrin": "ibuprofen",
    "nurofen": "ibuprofen",
    "coumadin": "warfarin",
    "disprin": "aspirin",
    "ecosprin": "aspirin",
    "loprin": "aspirin",
    "asa": "aspirin",
    "aleve": "naproxen",
    "lipitor": "atorvastatin",
    "zocor": "simvastatin",
    "prilosec": "omeprazole",
    "losec": "omeprazole",
    "nexium": "esomeprazole",
    "plavix": "clopidogrel",
    "zoloft": "sertraline",
    "prozac": "fluoxetine",
    "lanoxin": "digoxin",
    "cordarone": "amiodarone",
    "aldactone": "spironolactone",
    "cozaar": "losartan",
    "zestril": "lisinopril",
    "prinivil": "lisinopril",
    "renitec": "enalapril",
    "altace": "ramipril",
    "tritace": "ramipril",
    "synthroid": "levothyroxine",
    "eltroxin": "levothyroxine",
    "thyrox": "levothyroxine",
    "flagyl": "metronidazole",
    "cifran": "ciprofloxacin",
    "ciplox": "ciprofloxacin",
    "augmentin": "amoxicillin",
    "amoxil": "amoxicillin",
    "co amoxiclav": "amoxicillin",
    "glucophage": "metformin",
    "glycomet": "metformin",
    "viagra": "sildenafil",
    "cialis": "tadalafil",
    "gtn": "nitroglycerin",
    "glyceryl trinitrate": "nitroglycerin",
    "ultram": "tramadol",
    "lasix": "furosemide",
    "calcium": "calcium carbonate",
    "iron": "ferrous sulfate",
    "potassium": "potassium chloride",
}


class DrugInteractionModel(BaseModel):
    """Known medicine-to-medicine interaction rules."""

    @property
    def table(self):
        return "drug_interactions"

    def all_rules(self):
        db = Database()
        try:
            return db.fetch_all(
                "SELECT id, drug_a, drug_b, severity, description "
                "FROM drug_interactions ORDER BY id"
            )
        finally:
            db.close()

    @staticmethod
    def normalize_name(name):
        return " ".join(str(name or "").split()).lower()

    @classmethod
    def canonical_name(cls, name):
        """Reduce a typed medicine name to a comparable generic form."""
        normalized = cls.normalize_name(name)
        if not normalized:
            return ""

        text = re.sub(r"[^a-z0-9]+", " ", normalized)
        tokens = []
        for token in text.split():
            if token in FORM_WORDS or token in UNIT_WORDS:
                continue
            if re.fullmatch(r"\d+(?:\.\d+)?", token):
                continue
            if re.fullmatch(r"\d+(?:\.\d+)?(?:mg|mcg|ug|g|ml|iu|l)", token):
                continue
            tokens.append(token)

        cleaned = " ".join(tokens) or normalized
        return DRUG_ALIASES.get(cleaned, cleaned)

    @classmethod
    def allergy_terms(cls, allergies):
        """Split a profile allergy field into unique (display, canonical) pairs."""
        if isinstance(allergies, (list, tuple)):
            raw = allergies
        else:
            raw = re.split(r"[,;\n]+", str(allergies or ""))

        terms = []
        seen = set()
        for item in raw:
            display = " ".join(str(item or "").split())
            canonical = cls.canonical_name(display)
            if canonical and canonical not in seen:
                seen.add(canonical)
                terms.append((display, canonical))
        return terms

    @classmethod
    def find_allergy_alerts(cls, medicine_names, allergies):
        """Return high-severity alerts when a medicine matches a recorded allergy."""
        terms = cls.allergy_terms(allergies)
        if not terms:
            return []

        alerts = []
        seen = set()
        for name in medicine_names:
            display = " ".join(str(name or "").split())
            canonical = cls.canonical_name(display)
            if not canonical or canonical in seen:
                continue
            seen.add(canonical)

            for allergy_display, allergy_canonical in terms:
                if (
                    canonical == allergy_canonical
                    or (len(allergy_canonical) >= 4 and allergy_canonical in canonical)
                    or (len(canonical) >= 4 and canonical in allergy_canonical)
                ):
                    alerts.append({
                        "medicine": display,
                        "allergy": allergy_display,
                        "severity": "high",
                        "severity_label": "Allergy alert",
                        "description": (
                            f"{display} may match your recorded allergy to "
                            f"{allergy_display}. Do not take it without confirming "
                            "with your doctor or pharmacist."
                        ),
                    })
                    break
        return alerts

    @classmethod
    def known_names(cls, rules):
        known = set()
        for rule in rules or []:
            for field in ("drug_a", "drug_b"):
                canonical = cls.canonical_name(rule.get(field))
                if canonical:
                    known.add(canonical)
        return known

    @classmethod
    def unknown_names(cls, medicine_names, rules=None):
        if rules is None:
            rules = DrugInteractionModel().all_rules()
        known = cls.known_names(rules)

        unknown = []
        seen = set()
        for name in medicine_names:
            display = str(name or "").strip()
            canonical = cls.canonical_name(name)
            if canonical and canonical not in known and canonical not in seen:
                seen.add(canonical)
                unknown.append(display)
        return unknown

    def suggestion_names(self, rules=None):
        if rules is None:
            rules = self.all_rules()

        by_canonical = {}
        for rule in rules or []:
            for field in ("drug_a", "drug_b"):
                display = " ".join(str(rule.get(field) or "").split())
                canonical = self.canonical_name(display)
                if canonical and canonical not in by_canonical:
                    by_canonical[canonical] = display
        return sorted(by_canonical.values(), key=str.lower)

    def find_conflicts(self, medicine_names, rules=None):
        """Return interaction alerts for pairs found in medicine_names."""
        if rules is None:
            rules = self.all_rules()

        seen_names = {}
        for name in medicine_names:
            display = str(name).strip()
            key = self.canonical_name(name)
            if key and key not in seen_names:
                seen_names[key] = display

        conflicts = []
        seen_pairs = set()
        for rule in rules:
            drug_a = self.canonical_name(rule.get("drug_a"))
            drug_b = self.canonical_name(rule.get("drug_b"))
            if not drug_a or not drug_b or drug_a == drug_b:
                continue
            if drug_a not in seen_names or drug_b not in seen_names:
                continue

            pair = tuple(sorted((drug_a, drug_b)))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)

            severity = (rule.get("severity") or "moderate").lower()
            conflicts.append({
                "medicines": [seen_names[drug_a], seen_names[drug_b]],
                "severity": severity,
                "severity_label": SEVERITY_LABELS.get(severity, "Warning"),
                "description": rule.get("description") or "",
            })

        conflicts.sort(key=lambda item: SEVERITY_ORDER.get(item["severity"], 1))
        return conflicts
