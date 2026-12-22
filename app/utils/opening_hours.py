"""Small parser for the human-written hours badges shown on facilities."""

import re
from datetime import datetime, timedelta, timezone


class OpeningHours:
    """Tell whether free-text facility opening hours cover the current time."""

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

    @classmethod
    def _parse_days(cls, text):
        days = set()
        for match in cls.DAY_PATTERN.finditer(text or ""):
            start = cls.DAY_ORDER.index(match.group(1).lower())
            if not match.group(2):
                days.add(start)
                continue
            end = cls.DAY_ORDER.index(match.group(2).lower())
            index = start
            while True:
                days.add(index)
                if index == end:
                    break
                index = (index + 1) % len(cls.DAY_ORDER)
        return days

    @classmethod
    def _parse_minutes(cls, token):
        match = cls.TIME_PATTERN.search(token)
        hour = int(match.group(1)) % 12
        if match.group(3).upper() == "PM":
            hour += 12
        return hour * 60 + int(match.group(2))

    @classmethod
    def is_open_now(cls, hours_text, now=None):
        """Return True when hours_text covers the current Nepal time.

        Handles "Open 24 hours", "Open daily, 6:00 AM - 9:00 PM",
        "Sun-Fri, ...; Sat, ...", "closed Mon", and split ranges joined by "&".
        Unknown or unparseable hours are treated as closed.
        """
        text = (hours_text or "").strip()
        if not text:
            return False

        if now is None:
            now = datetime.now(cls.NEPAL_TZ)
        elif now.tzinfo is not None:
            now = now.astimezone(cls.NEPAL_TZ)

        today = (now.weekday() + 1) % 7
        current = now.hour * 60 + now.minute

        for raw_segment in text.split(";"):
            segment = raw_segment.strip()
            if not segment:
                continue
            lowered = segment.lower()
            if lowered.startswith("closed"):
                continue

            has_24_hours = bool(re.search(r"\b24\s*hours?\b|\b24/7\b", lowered))
            ranges = cls.TIME_RANGE_PATTERN.findall(segment)
            days = set(range(7)) if "daily" in lowered else cls._parse_days(segment)
            if not days and (has_24_hours or ranges):
                days = set(range(7))
            if today not in days:
                continue
            if has_24_hours:
                return True

            for start_token, end_token in ranges:
                start = cls._parse_minutes(start_token)
                end = cls._parse_minutes(end_token)
                if end <= start:
                    end = 1440 if end == 0 else end + 1440
                if start <= current < end or start <= current + 1440 < end:
                    return True

        return False


NEPAL_TZ = OpeningHours.NEPAL_TZ
DAY_ORDER = OpeningHours.DAY_ORDER
DAY_PATTERN = OpeningHours.DAY_PATTERN
TIME_RANGE_PATTERN = OpeningHours.TIME_RANGE_PATTERN
TIME_PATTERN = OpeningHours.TIME_PATTERN
_parse_days = OpeningHours._parse_days
_parse_minutes = OpeningHours._parse_minutes
is_open_now = OpeningHours.is_open_now
