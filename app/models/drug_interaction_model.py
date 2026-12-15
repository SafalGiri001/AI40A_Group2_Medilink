from app.models.base_model import BaseModel
from app.models.database import Database

SEVERITY_LABELS = {
    "high": "High risk",
    "moderate": "Warning",
    "low": "Advisory",
}
SEVERITY_ORDER = {"high": 0, "moderate": 1, "low": 2}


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

    def find_conflicts(self, medicine_names, rules=None):
        """Return interaction alerts for pairs found in medicine_names."""
        if rules is None:
            rules = self.all_rules()

        seen_names = {}
        for name in medicine_names:
            key = self.normalize_name(name)
            if key and key not in seen_names:
                seen_names[key] = str(name).strip()

        conflicts = []
        seen_pairs = set()
        for rule in rules:
            drug_a = self.normalize_name(rule.get("drug_a"))
            drug_b = self.normalize_name(rule.get("drug_b"))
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
