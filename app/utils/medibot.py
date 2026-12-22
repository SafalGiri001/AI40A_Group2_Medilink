import json
import os
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request

try:
    import config
except ModuleNotFoundError:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import config


DISCLAIMER = (
    "MediBot gives general health information, not a medical diagnosis or a "
    "substitute for a doctor. Always consult a qualified healthcare professional."
)
EMERGENCY_REPLY = (
    "This may be a medical emergency. Call 102 for an ambulance or go to the "
    "nearest emergency department immediately. For urgent guidance, call the "
    "24/7 Medical Helpline at 1115."
)
UNAVAILABLE_REPLY = (
    "MediBot is temporarily unavailable. Please try again shortly. For urgent "
    "symptoms, call your local emergency number or use Emergency Support."
)
SYSTEM_PROMPT = (
    "You are MediBot, the MediLink health information assistant. Give concise, "
    "general health information and platform guidance. MediLink has doctor "
    "search, a hospital directory, a facility map with directions, health "
    "history, a medical report vault, prescription upload and records, a "
    "medicine conflict checker, first aid guides, emergency support and a "
    "profile. MediLink does not book appointments or provide online "
    "consultations; never claim it does. Never diagnose, prescribe, "
    "or claim to replace a doctor. Do not request or repeat sensitive personal "
    "identifiers. If the user describes an emergency, tell them to contact local "
    "emergency services immediately. In Nepal, use these verified numbers when "
    "relevant: 102 for an ambulance, 1166 for poison control, 1115 for the 24/7 "
    "medical helpline, 4412505 for cardiac emergencies, 4411550 for pediatric "
    "emergencies and 4221119 for trauma. Never invent emergency numbers. Keep "
    "replies under 150 words. Use plain text without Markdown headings or "
    "tables. The interface already shows a medical disclaimer, so do not add "
    "another disclaimer to your reply."
)


class RulePatterns:
    """Compile the regex patterns used by MediBot's safety and FAQ rules."""

    @staticmethod
    def compile_rules(*expressions):
        return tuple(
            re.compile(expression, re.IGNORECASE) for expression in expressions
        )


_patterns = RulePatterns.compile_rules


AMBULANCE_SERVICE = {
    "key": "ambulance",
    "sentence": "Call 102 (National Ambulance Service) for an ambulance immediately.",
}
MEDICAL_HELPLINE_SERVICE = {
    "key": "helpline",
    "sentence": "For urgent guidance, call the 24/7 Medical Helpline at 1115.",
}
POISON_SERVICE = {
    "key": "poison",
    "sentence": "Call the Poison Control Helpline at 1166 immediately.",
}
CARDIAC_SERVICE = {
    "key": "cardiac",
    "sentence": "Call the 24/7 Cardiac Emergency line at 4412505.",
}
TRAUMA_SERVICE = {
    "key": "trauma",
    "sentence": "Call the Emergency Trauma Center at 4221119.",
}
PEDIATRIC_SERVICE = {
    "key": "pediatric",
    "sentence": "For a child, call the Pediatric Emergency Ward at 4411550.",
}

EMERGENCY_PATTERNS = _patterns(
    r"\bemergency\b",
    r"\bambulance\b",
    r"\bchest (?:pain|tightness|pressure)\b",
    r"\bheart attack\b",
    r"\b(?:can't|cannot|can not|hard to|difficulty|trouble) breath(?:e|ing)?\b",
    r"\b(?:shortness of breath|not breathing|stopped breathing)\b",
    r"\b(?:severe|heavy|uncontrolled) bleeding\b",
    r"\bbleeding (?:heavily|a lot|won't stop)\b",
    r"\b(?:unconscious|passed out|unresponsive|fainted)\b",
    r"\b(?:stroke|face drooping|slurred speech|sudden weakness)\b",
    r"\b(?:seizure|convulsion)\b",
    r"\b(?:overdose|poisoned|poisoning)\b",
    r"\b(?:suicide|suicidal|kill myself|self[- ]harm|end my life)\b",
    r"\b(?:severe head injury|major accident|car accident|road accident)\b",
)

EMERGENCY_RULES = (
    {
        "key": "self_harm",
        "patterns": _patterns(
            r"\b(?:suicide|suicidal|kill myself|self[- ]harm|end my life|"
            r"want to die|hurt myself)\b",
        ),
        "lead": "This may be a mental health crisis.",
        "services": (AMBULANCE_SERVICE, MEDICAL_HELPLINE_SERVICE),
        "advice": "Do not stay alone: contact someone you trust.",
    },
    {
        "key": "poisoning",
        "patterns": _patterns(
            r"\b(?:overdose|poisoned|poisoning|poison control)\b",
            r"\b(?:swallowed|drank|ate|took)\b.{0,30}\b(?:poison|bleach|"
            r"chemical|detergent|pesticide|button battery|too many)\b",
        ),
        "lead": "This may be a poisoning or overdose emergency.",
        "services": (POISON_SERVICE, AMBULANCE_SERVICE),
        "advice": "Bring the container or medicine packaging with you if it is safe to do so.",
    },
    {
        "key": "cardiac",
        "patterns": _patterns(
            r"\bchest (?:pain|tightness|pressure)\b",
            r"\b(?:heart attack|cardiac arrest|cardiac emergency)\b",
        ),
        "lead": "This may be a cardiac emergency.",
        "services": (AMBULANCE_SERVICE, CARDIAC_SERVICE),
        "advice": "Do not drive yourself.",
    },
    {
        "key": "trauma",
        "patterns": _patterns(
            r"\b(?:severe|heavy|uncontrolled) bleeding\b",
            r"\bbleeding (?:heavily|a lot|won't stop)\b",
            r"\b(?:severe head injury|major accident|car accident|road accident|"
            r"major trauma|deep wound|stabbed|gunshot)\b",
            r"\b(?:severe|major|deep|chemical|electrical) burns?\b",
        ),
        "lead": "This may be a trauma emergency.",
        "services": (AMBULANCE_SERVICE, TRAUMA_SERVICE),
        "advice": "Keep firm pressure on any bleeding and keep the person as still as possible.",
    },
    {
        "key": "pediatric",
        "patterns": _patterns(
            r"\bpediatric emergency\b",
            r"\b(?:child|children|infant|baby|toddler|kid)\b(?=.*\b(?:poison|"
            r"overdose|seizure|unconscious|unresponsive|not breathing|can'?t "
            r"breathe|cannot breathe|difficulty breathing|bleeding|burns?|head "
            r"injury|fell|fall|accident|allergic reaction|swelling|emergency)\b)",
        ),
        "lead": "This may be a pediatric emergency.",
        "services": (AMBULANCE_SERVICE, PEDIATRIC_SERVICE),
        "advice": "",
    },
    {
        "key": "critical",
        "patterns": _patterns(
            r"\b(?:can't|cannot|can not|hard to|difficulty|trouble) breath(?:e|ing)?\b",
            r"\b(?:shortness of breath|not breathing|stopped breathing|choking|choked)\b",
            r"\b(?:unconscious|passed out|unresponsive|fainted)\b",
            r"\b(?:stroke|face drooping|slurred speech|sudden weakness)\b",
            r"\b(?:seizure|convulsion)\b",
            r"\b(?:anaphylaxis|severe allergic reaction|serious allergic reaction|"
            r"throat (?:is )?(?:swelling|closing))\b",
        ),
        "lead": "This may be a life-threatening emergency.",
        "services": (AMBULANCE_SERVICE, MEDICAL_HELPLINE_SERVICE),
        "advice": "",
    },
)

FAQ_RULES = (
    {
        "patterns": _patterns(
            r"\b(?:find|search|look for|see|choose)\b.{0,30}\bdoctors?\b",
            r"\bdoctor (?:search|directory|profile|list)\b",
            r"\b(?:cardiologist|dermatologist|pediatrician|gynecologist|"
            r"neurologist|psychiatrist|orthopedic|specialist)\b",
        ),
        "reply": (
            "Open Find a Doctor to search doctors by name, city, specialty "
            "or consultation type."
        ),
        "endpoint": "doctors.search",
        "label": "Find a Doctor",
    },
    {
        "patterns": _patterns(
            r"\bhospital (?:directory|search|list)\b",
            r"\b(?:find|search|browse|list) hospitals\b",
        ),
        "reply": (
            "Open the Hospital Directory to browse hospitals by city, category "
            "and 24/7 availability."
        ),
        "endpoint": "map.hospital_search",
        "label": "Hospital Directory",
    },
    {
        "patterns": _patterns(
            r"\b(?:facility|interactive) map\b",
            r"\b(?:nearest|closest|nearby)\b.{0,25}\b(?:hospital|pharmacy|clinic|"
            r"trauma cent(?:er|re)|facility)\b",
            r"\b(?:hospital|pharmacy|clinic|trauma cent(?:er|re)|facility)\b"
            r".{0,20}\b(?:near me|nearby|around me)\b",
            r"\b(?:find|search|show|locate)\b.{0,30}\b(?:hospital|pharmacy|clinic|"
            r"trauma cent(?:er|re)|facility)\b.{0,30}\b(?:near me|nearby|on the map|map)\b",
            r"\b(?:pharmacy|pharmacies|trauma cent(?:er|re))\b",
        ),
        "reply": (
            "Use the Facility Map to find nearby hospitals, trauma centers and "
            "pharmacies and get directions."
        ),
        "endpoint": "map.facility_map",
        "label": "Facility Map",
    },
    {
        "patterns": _patterns(
            r"\b(?:prescription|medicine|drug)s?\s+"
            r"(?:checker|check|interactions?|conflicts?)\b",
            r"\b(?:interactions?|conflicts?)\b.{0,30}\b(?:medicines?|drugs?|prescriptions?)\b",
            r"\b(?:medicines?|drugs?|prescriptions?)\b.{0,30}\b"
            r"(?:interact\w*|conflicts?|safe to (?:take|combine|mix))\b",
        ),
        "reply": (
            "Open the Prescription Checker to compare medicines against your "
            "active prescriptions and recorded allergies."
        ),
        "endpoint": "prescriptions.checker",
        "label": "Prescription Checker",
    },
    {
        "patterns": _patterns(
            r"\bupload\b.{0,30}\bprescription\b",
            r"\b(?:add|scan|save)\b.{0,20}\bprescription\b",
        ),
        "reply": (
            "Open Upload Prescription to add a prescription photo or document "
            "to your private records."
        ),
        "endpoint": "prescription_records.upload",
        "label": "Upload a Prescription",
    },
    {
        "patterns": _patterns(
            r"\bprescription (?:records?|history)\b",
            r"\b(?:my|saved|view|see)\b.{0,15}\bprescriptions?\b",
        ),
        "reply": (
            "Open Prescription Records to view, search and manage your saved "
            "prescriptions."
        ),
        "endpoint": "prescription_records.dashboard",
        "label": "Prescription Records",
    },
    {
        "patterns": _patterns(
            r"\b(?:health|medical) history\b",
            r"\b(?:past conditions|past diagnoses)\b",
        ),
        "reply": (
            "Open Health History to view and update your conditions, surgeries "
            "and family history."
        ),
        "endpoint": "health_history.index",
        "label": "Health History",
    },
    {
        "patterns": _patterns(
            r"\breport vault\b",
            r"\b(?:medical|health) reports?\b",
            r"\b(?:upload|share|view)\b.{0,20}\breports?\b",
            r"\bhealth documents?\b",
        ),
        "reply": (
            "Open My Health to upload medical reports, organize them in your "
            "vault and manage sharing."
        ),
        "endpoint": "vault.vault",
        "label": "My Health",
    },
    {
        "patterns": _patterns(
            r"\bfirst aid\b",
            r"\b(?:cpr|burns?|sprains?|nosebleeds?|fractures?)\b",
        ),
        "reply": (
            "Open First Aid for step-by-step guidance on common injuries and "
            "emergencies."
        ),
        "endpoint": "pages.first_aid",
        "label": "First Aid",
    },
    {
        "patterns": _patterns(
            r"\bprofile\b",
            r"\b(?:change|update)\b.{0,20}\b(?:password|account details|allergies)\b",
        ),
        "reply": (
            "Open your Profile to update account details, allergies and "
            "emergency contact information."
        ),
        "endpoint": "profile.profile",
        "label": "Profile",
    },
)


class MediBotUnavailableError(RuntimeError):
    """The external provider cannot answer right now."""


MAX_HISTORY_MESSAGES = 8
MAX_HISTORY_ITEMS = 40


class MediBot:
    """Rule-based safety checks, FAQ routing and AI replies for MediBot."""

    DISCLAIMER = DISCLAIMER
    EMERGENCY_REPLY = EMERGENCY_REPLY
    UNAVAILABLE_REPLY = UNAVAILABLE_REPLY
    SYSTEM_PROMPT = SYSTEM_PROMPT
    MAX_HISTORY_MESSAGES = MAX_HISTORY_MESSAGES
    MAX_HISTORY_ITEMS = MAX_HISTORY_ITEMS

    @staticmethod
    def normalize_history(history):
        if not isinstance(history, list):
            return []

        normalized = []
        for item in history:
            if not isinstance(item, dict):
                continue
            role = item.get("role")
            text = item.get("text")
            if role not in ("user", "assistant") or not isinstance(text, str):
                continue
            text = text.strip()
            if not text:
                continue
            normalized.append(
                {
                    "role": role,
                    "text": text[: config.MEDIBOT_MAX_MESSAGE],
                }
            )
        return normalized[-MAX_HISTORY_MESSAGES:]

    @staticmethod
    def _normalize(message):
        text = str(message or "").strip().lower().replace("\u2019", "'")
        return re.sub(r"\s+", " ", text)

    @staticmethod
    def _matching_emergency_rules(text):
        return [
            rule
            for rule in EMERGENCY_RULES
            if any(pattern.search(text) for pattern in rule["patterns"])
        ]

    @classmethod
    def is_emergency(cls, message):
        text = cls._normalize(message)
        return any(pattern.search(text) for pattern in EMERGENCY_PATTERNS) or bool(
            cls._matching_emergency_rules(text)
        )

    @classmethod
    def emergency_reply(cls, message):
        rules = cls._matching_emergency_rules(cls._normalize(message))
        if not rules:
            return EMERGENCY_REPLY

        parts = [rules[0]["lead"]]
        seen_services = set()
        for rule in rules:
            for service in rule["services"]:
                if service["key"] in seen_services:
                    continue
                seen_services.add(service["key"])
                parts.append(service["sentence"])

        seen_advice = set()
        for rule in rules:
            advice = rule.get("advice")
            if advice and advice not in seen_advice:
                seen_advice.add(advice)
                parts.append(advice)
        parts.append("Go to the nearest emergency department immediately.")
        return " ".join(parts)

    @classmethod
    def find_faq(cls, message):
        text = cls._normalize(message)
        for rule in FAQ_RULES:
            if any(pattern.search(text) for pattern in rule["patterns"]):
                return rule
        return None

    @classmethod
    def answer_message(cls, message, history=None):
        if cls.is_emergency(message):
            return {
                "reply": cls.emergency_reply(message),
                "intent": "emergency",
                "emergency": True,
                "link_endpoint": "emergency.emergency_support",
                "link_label": "Open Emergency Support",
                "source": "safety_rules",
            }

        faq = cls.find_faq(message)
        if faq:
            return {
                "reply": faq["reply"],
                "intent": "faq",
                "emergency": False,
                "link_endpoint": faq["endpoint"],
                "link_label": faq["label"],
                "source": "faq",
            }

        return {
            "reply": generate_reply(message, history),
            "intent": "health",
            "emergency": False,
            "link_endpoint": None,
            "link_label": None,
            "source": "provider",
        }

    @staticmethod
    def _ssl_context():
        cafile = None
        try:
            import certifi

            cafile = certifi.where()
        except ImportError:
            defaults = ssl.get_default_verify_paths().cafile
            if not (defaults and os.path.exists(defaults)):
                for candidate in (
                    "/etc/ssl/cert.pem",
                    "/etc/ssl/certs/ca-certificates.crt",
                ):
                    if os.path.exists(candidate):
                        cafile = candidate
                        break
        return ssl.create_default_context(cafile=cafile)

    @staticmethod
    def _provider_url():
        model = urllib.parse.quote(config.MEDIBOT_MODEL, safe="")
        key = urllib.parse.quote(config.MEDIBOT_API_KEY, safe="")
        return (
            f"{config.MEDIBOT_API_URL.rstrip('/')}/models/{model}"
            f":generateContent?key={key}"
        )

    @classmethod
    def _build_payload(cls, message, history=None):
        contents = []
        for item in cls.normalize_history(history):
            contents.append(
                {
                    "role": "model" if item["role"] == "assistant" else "user",
                    "parts": [{"text": item["text"]}],
                }
            )
        contents.append({"role": "user", "parts": [{"text": message}]})
        return {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 256},
        }

    @staticmethod
    def _extract_reply(payload):
        try:
            candidates = payload["candidates"]
            parts = candidates[0]["content"]["parts"]
            reply = " ".join(
                part["text"].strip()
                for part in parts
                if isinstance(part, dict) and isinstance(part.get("text"), str)
            ).strip()
        except (KeyError, IndexError, TypeError) as error:
            raise MediBotUnavailableError(
                "MediBot provider returned an invalid reply."
            ) from error

        if not reply:
            raise MediBotUnavailableError("MediBot provider returned an empty reply.")
        return reply

    @classmethod
    def generate_reply(cls, message, history=None):
        if not (
            config.MEDIBOT_API_KEY and config.MEDIBOT_API_URL and config.MEDIBOT_MODEL
        ):
            raise MediBotUnavailableError("MediBot provider is not configured.")

        request = urllib.request.Request(
            cls._provider_url(),
            data=json.dumps(cls._build_payload(message, history)).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(
                request, timeout=config.MEDIBOT_TIMEOUT, context=cls._ssl_context()
            ) as response:
                raw = response.read().decode("utf-8")
            payload = json.loads(raw)
        except (
            urllib.error.HTTPError,
            urllib.error.URLError,
            TimeoutError,
            OSError,
            ValueError,
        ) as error:
            raise MediBotUnavailableError("MediBot provider is unavailable.") from error

        return cls._extract_reply(payload)


normalize_history = MediBot.normalize_history
_normalize = MediBot._normalize
_matching_emergency_rules = MediBot._matching_emergency_rules
is_emergency = MediBot.is_emergency
emergency_reply = MediBot.emergency_reply
find_faq = MediBot.find_faq
answer_message = MediBot.answer_message
_ssl_context = MediBot._ssl_context
_provider_url = MediBot._provider_url
_build_payload = MediBot._build_payload
_extract_reply = MediBot._extract_reply
generate_reply = MediBot.generate_reply
