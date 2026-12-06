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
# SIMULATED demo centres (not real Maruti dealerships): named after well-known areas so callers
# can pick the one near them. Adding a city or centre = one line here.
CENTRES = {
    "Mumbai": ["Andheri", "Thane", "Worli", "Navi Mumbai", "Borivali"],
    "Delhi": ["Okhla", "Dwarka", "Rohini", "Saket"],
    "Bengaluru": ["Whitefield", "Koramangala", "JP Nagar", "Hebbal"],
    "Pune": ["Kothrud", "Hinjewadi", "Viman Nagar", "Hadapsar"],
    "Hyderabad": ["Gachibowli", "Kukatpally", "Secunderabad"],
    "Chennai": ["Anna Nagar", "Velachery", "OMR"],
    "Kolkata": ["Salt Lake", "Park Street", "Behala"],
    "Ahmedabad": ["SG Highway", "Navrangpura"],
    "Jaipur": ["Malviya Nagar", "Vaishali Nagar"],
    "Lucknow": ["Gomti Nagar", "Hazratganj"],
    "Gurugram": ["Cyber City", "Sohna Road"],
    "Noida": ["Sector 18", "Sector 62"],
    "Chandigarh": ["Sector 17", "Industrial Area"],
    "Nagpur": ["Dharampeth", "Wardha Road"],
    "Nashik": ["College Road", "Nashik Road"],
    "Kochi": ["Edappally", "Vyttila"],
}
CITIES = list(CENTRES)
# Every 30 minutes, 9:30 AM to 5:30 PM, Monday to Saturday
TIMES = [f"{h:02d}:{m:02d}" for h in range(9, 18) for m in (0, 30) if "09:30" <= f"{h:02d}:{m:02d}" <= "17:30"]
DAYS_AHEAD = 7
# Current passenger line-up on marutisuzuki.com (Arena) and nexaexperience.com (NEXA), checked 5 Dec 2026
TEST_DRIVE_MODELS = [
    "S-Presso", "Alto K10", "Celerio", "Wagon R", "Eeco", "Swift", "Dzire", "Brezza", "Ertiga", "Victoris",
    "Baleno", "Fronx", "Grand Vitara", "XL6", "Jimny", "Invicto", "e VITARA",
]
MODEL_ALIASES = {"swiftdzire": "Dzire", "altok10": "Alto K10", "alto": "Alto K10", "evitara": "e VITARA",
                 "vitara": "Grand Vitara", "grandvitara": "Grand Vitara", "spresso": "S-Presso"}
# Demo rule: every demo centre has a demo car of every model (Arena and NEXA models alike). Real
# dealers differ, so Riya says the dealer confirms the demo car. To make a model unavailable at a
# centre, list it here, e.g. {("Delhi", "Saket"): {"Invicto"}}; Riya then offers the other centres.
UNAVAILABLE_AT: dict[tuple[str, str], set[str]] = {}


def model_network(model: str) -> str:
    from ..knowledge.model_facts import MODELS
    return MODELS[model]["network"]


def model_at_centre(model: str, city: str, centre: str) -> bool:
    return model not in UNAVAILABLE_AT.get((city, centre), set())


def centres_with_model(model: str, city: str) -> list[str]:
    return [c for c in CENTRES.get(city, []) if model_at_centre(model, city, c)]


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
    alias = {"bangalore": "bengaluru", "new delhi": "delhi", "bombay": "mumbai", "poona": "pune",
             "gurgaon": "gurugram", "calcutta": "kolkata", "madras": "chennai", "cochin": "kochi",
             "मुंबई": "mumbai", "दिल्ली": "delhi", "पुणे": "pune", "बेंगलुरु": "bengaluru", "नागपुर": "nagpur",
             "नाशिक": "nashik", "हैदराबाद": "hyderabad", "जयपुर": "jaipur", "लखनऊ": "lucknow"}
    c = alias.get(c, c)
    return next((x for x in CITIES if x.lower() == c), None)


def norm_centre(city: str, centre: str) -> str | None:
    """Centre inside a (normalised) city. Blank is None: Riya never picks a centre for the caller."""
    options = CENTRES[city]
    if not centre.strip():
        return None
    c = centre.strip().lower()
    return next((x for x in options if x.lower() in c or c in x.lower()), None)


def location_key(city: str, centre: str) -> str:
    return f"{city} - {centre}"


def norm_model(model: str) -> str | None:
    m = re.sub(r"[^a-z0-9]", "", model.lower())
    return next((x for x in TEST_DRIVE_MODELS if re.sub(r"[^a-z0-9]", "", x.lower()) == m),
                MODEL_ALIASES.get(m))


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


_DEV = {ord(c): str(i) for i, c in enumerate("०१२३४५६७८९")}


def phone_runs(text: str) -> list[str]:
    """Digit runs of 8+ digits in what the caller said (spoken in groups, Devanagari digits ok).
    Dates (2026-12-07) and the helpline are not phone numbers."""
    t = text.translate(_DEV)
    t = re.sub(r"\b\d{4}-\d{2}-\d{2}\b|1800[\s-]?\d{3}[\s-]?\d{4}", " ", t)
    t = re.sub(r"(?<=\d)[\s\-.,](?=\d)", "", t)
    return [r for r in re.findall(r"\d{8,}", t)]


def pretty_time(t: str) -> str:
    h, m = int(t[:2]), int(t[3:5])
    hh = h if h <= 12 else h - 12
    return f"{hh}{':' + t[3:5] if m else ''} {'AM' if h < 12 else 'PM'}"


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
