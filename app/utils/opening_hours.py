"""Small parser for the human-written hours badges shown on facilities."""

import re
from datetime import datetime, timedelta, timezone

NEPAL_TZ = timezone(timedelta(hours=5, minutes=45))

DAY_ORDER = ("sun", "mon", "tue", "wed", "thu", "fri", "sat")
DAY_PATTERN = re.compile(
    r"\b(sun|mon|tue|wed|thu|fri|sat)(?:\s*[-–]\s*(sun|mon|tue|wed|thu|fri|sat))?\b",
    re.IGNORECASE,
)
TIME_RANGE_PATTERN = re.compile(
    r"(\d{1,2}:\d{2}\s*[AP]M)\s*[-–]\s*(\d{1,2}:\d{2}\s*[AP]M)", re.IGNORECASE
)
TIME_PATTERN = re.compile(r"(\d{1,2}):(\d{2})\s*([AP]M)", re.IGNORECASE)
OPEN_24_HOURS_PATTERN = re.compile(
    r"\b24[\s-]*(?:/\s*7|hours?|hrs?)\b|\bround[- ]the[- ]clock\b",
    re.IGNORECASE,
)


def is_open_24_hours(hours_text):
    """Return True only for explicit 24-hour/24-7 wording, not any '24'."""
    return bool(OPEN_24_HOURS_PATTERN.search((hours_text or "").strip()))


def _parse_days(text):
    days = set()
    for match in DAY_PATTERN.finditer(text or ""):
        start = DAY_ORDER.index(match.group(1).lower())
        if not match.group(2):
            days.add(start)
            continue
        end = DAY_ORDER.index(match.group(2).lower())
        index = start
        while True:
            days.add(index)
            if index == end:
                break
            index = (index + 1) % len(DAY_ORDER)
    return days


def _parse_minutes(token):
    match = TIME_PATTERN.search(token)
    hour = int(match.group(1)) % 12
    if match.group(3).upper() == "PM":
        hour += 12
    return hour * 60 + int(match.group(2))


def is_open_now(hours_text, now=None):
    """Return True when hours_text covers the current Nepal time.

    Handles "Open 24 hours", "Open daily, 6:00 AM - 9:00 PM",
    "Sun-Fri, ...; Sat, ...", "closed Mon", and split ranges joined by "&".
    Unknown or unparseable hours are treated as closed.
    """
    text = (hours_text or "").strip()
    if not text:
        return False

    if now is None:
        now = datetime.now(NEPAL_TZ)
    elif now.tzinfo is not None:
        now = now.astimezone(NEPAL_TZ)

    today = (now.weekday() + 1) % 7
    current = now.hour * 60 + now.minute

    for raw_segment in text.split(";"):
        segment = raw_segment.strip()
        if not segment:
            continue
        lowered = segment.lower()
        if lowered.startswith("closed"):
            continue

        has_24_hours = is_open_24_hours(lowered)
        ranges = TIME_RANGE_PATTERN.findall(segment)
        days = set(range(7)) if "daily" in lowered else _parse_days(segment)
        if not days and (has_24_hours or ranges):
            days = set(range(7))
        if today not in days:
            continue
        if has_24_hours:
            return True

        for start_token, end_token in ranges:
            start = _parse_minutes(start_token)
            end = _parse_minutes(end_token)
            if end <= start:
                end = 1440 if end == 0 else end + 1440
            if start <= current < end or start <= current + 1440 < end:
                return True

    return False
