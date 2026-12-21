from datetime import date, datetime, time, timedelta
import re

FOLLOW_UP_TYPE = "follow_up"
DEFAULT_FOLLOW_UP_REMINDER = "At time"
CLOSED_REMINDER_STATUSES = {"dismissed", "completed", "cancelled", "canceled"}
ALLOWED_SNOOZE_MINUTES = (5, 10, 15, 30, 60)
DEFAULT_SNOOZE_MINUTES = 10

LEAD_MINUTES = {
    "": 0,
    "at time": 0,
    "10 minutes before": 10,
    "15 minutes before": 15,
    "30 minutes before": 30,
    "1 hour before": 60,
    "2 hours before": 120,
    "1 day before": 1440,
}

TIME_PATTERN = re.compile(r"^(\d{1,2}):(\d{2})$")


def normalize_time(value):
    match = TIME_PATTERN.match(str(value or "").strip())
    if not match:
        return None
    hours = int(match.group(1))
    minutes = int(match.group(2))
    if hours > 23 or minutes > 59:
        return None
    return f"{hours:02d}:{minutes:02d}"


def parse_local_datetime(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, date):
        return datetime.combine(value, time.min)
    text = str(value).strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone().replace(tzinfo=None)
    return parsed.replace(microsecond=0)


def format_local_datetime(value):
    parsed = parse_local_datetime(value)
    return parsed.strftime("%Y-%m-%dT%H:%M:%S") if parsed else ""


def format_clock(value):
    clock = normalize_time(value)
    if clock:
        hour, minute = (int(part) for part in clock.split(":"))
    else:
        parsed = parse_local_datetime(value)
        if not parsed:
            return ""
        hour, minute = parsed.hour, parsed.minute
    suffix = "AM" if hour < 12 else "PM"
    hour12 = hour % 12 or 12
    return f"{hour12}:{minute:02d} {suffix}"


def format_snooze_label(value, now=None):
    parsed = parse_local_datetime(value)
    if not parsed:
        return ""
    now = now or datetime.now()
    clock = format_clock(parsed)
    if parsed.date() == now.date():
        return clock
    if parsed.year == now.year:
        return f"{parsed.day} {parsed.strftime('%b')}, {clock}"
    return f"{parsed.day} {parsed.strftime('%b %Y')}, {clock}"


def lead_minutes(value):
    return LEAD_MINUTES.get(str(value or "").strip().lower(), 0)


def _event_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def event_window(event_date, start_time, end_time=None):
    event_day = _event_date(event_date)
    start = normalize_time(start_time)
    if not event_day or not start:
        return None, None
    start_hour, start_minute = (int(part) for part in start.split(":"))
    start_dt = datetime(
        event_day.year, event_day.month, event_day.day, start_hour, start_minute
    )
    end = normalize_time(end_time)
    if end:
        end_hour, end_minute = (int(part) for part in end.split(":"))
        end_dt = datetime(
            event_day.year, event_day.month, event_day.day, end_hour, end_minute
        )
        if end_dt <= start_dt:
            end_dt = start_dt + timedelta(minutes=30)
    else:
        end_dt = start_dt + timedelta(minutes=30)
    return start_dt, end_dt


def reminder_timing(event, now=None):
    now = now or datetime.now()
    event = event or {}
    empty = {
        "notify_at": "",
        "snoozed_until": "",
        "active": False,
        "due": False,
        "is_snoozed": False,
        "snoozed_label": "",
    }
    if event.get("type") != FOLLOW_UP_TYPE:
        return empty

    start_dt, end_dt = event_window(
        event.get("date"), event.get("start"), event.get("end")
    )
    if not start_dt:
        return empty

    base_notify = start_dt - timedelta(minutes=lead_minutes(event.get("reminder")))
    snoozed_until = parse_local_datetime(event.get("snoozed_until"))
    notify_at = snoozed_until or base_notify
    status = str(event.get("status") or "").strip().lower()
    closed = status in CLOSED_REMINDER_STATUSES
    active = not closed and end_dt >= now

    return {
        "notify_at": format_local_datetime(notify_at),
        "snoozed_until": format_local_datetime(snoozed_until),
        "active": active,
        "due": active and notify_at <= now,
        "is_snoozed": bool(snoozed_until) and not closed and active,
        "snoozed_label": (
            format_snooze_label(snoozed_until, now)
            if snoozed_until and not closed and active
            else ""
        ),
    }
