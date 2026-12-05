"""Booking rules, enforced in code (not in the prompt).

Shared by test_drive and service. The model can only book a slot this file
says exists and is free.
"""

from __future__ import annotations

import re
import secrets
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
CITIES = ["Mumbai", "Delhi", "Bengaluru", "Pune"]
# SIMULATED demo centres (not real Maruti dealerships). Two per city so "find a centre" is a real step.
CENTRES = {
    "Mumbai": ["Andheri", "Thane"],
    "Delhi": ["Okhla", "Dwarka"],
    "Bengaluru": ["Whitefield", "Koramangala"],
    "Pune": ["Kothrud", "Hinjewadi"],
}
TIMES = ["10:00", "11:00", "12:00", "13:00", "14:00", "15:00", "16:00", "17:00"]
DAYS_AHEAD = 7
TEST_DRIVE_MODELS = [
    "Alto K10", "Wagon R", "Swift", "Dzire", "Brezza", "Ertiga", "Baleno", "Fronx", "Grand Vitara",
]
SERVICE_TYPES = ["free service", "paid periodic service", "repair / inspection"]


def today() -> date:
    return datetime.now(IST).date()


def open_dates() -> list[date]:
    """Next DAYS_AHEAD days excluding Sundays, starting tomorrow."""
    out, d = [], today()
    while len(out) < DAYS_AHEAD:
        d += timedelta(days=1)
        if d.weekday() != 6:
            out.append(d)
    return out


def norm_city(city: str) -> str | None:
    c = city.strip().lower()
    alias = {"bangalore": "bengaluru", "new delhi": "delhi", "bombay": "mumbai", "poona": "pune"}
    c = alias.get(c, c)
    return next((x for x in CITIES if x.lower() == c), None)


def norm_centre(city: str, centre: str) -> str | None:
    """Centre inside a (normalised) city. Blank means the city's first centre."""
    options = CENTRES[city]
    if not centre.strip():
        return options[0]
    c = centre.strip().lower()
    return next((x for x in options if x.lower() in c or c in x.lower()), None)


def location_key(city: str, centre: str) -> str:
    return f"{city} - {centre}"


def norm_model(model: str) -> str | None:
    m = re.sub(r"[^a-z0-9]", "", model.lower())
    return next((x for x in TEST_DRIVE_MODELS if re.sub(r"[^a-z0-9]", "", x.lower()) == m), None)


def norm_date(value: str) -> date | None:
    try:
        d = date.fromisoformat(value.strip())
    except ValueError:
        return None
    return d if d in open_dates() else None


def norm_time(value: str) -> str | None:
    v = value.strip().lower().replace(".", ":")
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", v)
    if not m:
        return None
    h, mins, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if ap == "pm" and h < 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    if ap is None and 1 <= h <= 5:  # "3 baje" almost always means 3 PM here
        h += 12
    t = f"{h:02d}:{mins:02d}"
    return t if t in TIMES else None


def norm_phone(phone: str) -> str | None:
    digits = re.sub(r"\D", "", phone)
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits if re.fullmatch(r"[6-9]\d{9}", digits) else None


def pretty_time(t: str) -> str:
    h = int(t[:2])
    return f"{h if h <= 12 else h - 12} {'AM' if h < 12 else 'PM'}"


def pretty_date(d: str) -> str:
    return date.fromisoformat(d).strftime("%A %d %B")


def spoken_phone(p: str) -> str:
    return " ".join(p[:5]) + ", " + " ".join(p[5:])


def new_booking_id(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(2).upper()}"


def clean(v) -> str:
    """Models sometimes send the string "null" / "none" for an empty optional field. Treat as empty."""
    v = "" if v is None else str(v).strip()
    return "" if v.lower() in {"null", "none", "undefined", "n/a", "na", "nil", "-"} else v

# Indian vehicle registration state / UT codes (first two letters of a number plate)
STATE_CODES = set("""AN AP AR AS BR CG CH DD DL DN GA GJ HP HR JH JK KA KL LA LD MH ML MN MP MZ NL OD OR PB PY RJ SK TN TR TS UK UP WB""".split())
