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
# SIMULATED schedule: every 30 minutes from 9:30 AM to 6:30 PM, seven days a week (mornings,
# afternoons and evenings, weekends included)
TIMES = [f"{h:02d}:{m:02d}" for h in range(9, 19) for m in (0, 30) if f"{h:02d}:{m:02d}" >= "09:30"]
# Parts of the day a caller can ask for ("Saturday evening")
PARTS = {"morning": ("09:30", "11:30"), "afternoon": ("12:00", "15:30"), "evening": ("16:00", "18:30")}
SAME_DAY_LEAD_MIN = 60  # a slot today must start at least this long from now (India time)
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
    """The next DAYS_AHEAD days starting tomorrow, Sundays included."""
    t = today()
    return [t + timedelta(days=i) for i in range(1, DAYS_AHEAD + 1)]


def today_times(now: datetime | None = None) -> list[str]:
    """Slots still open today in India time: at least SAME_DAY_LEAD_MIN minutes from now."""
    now = now or datetime.now(IST)
    cut = now.hour * 60 + now.minute + SAME_DAY_LEAD_MIN
    return [t for t in TIMES if int(t[:2]) * 60 + int(t[3:]) >= cut]


def bookable_dates() -> list[date]:
    """Today (while slots remain, India time) plus the next DAYS_AHEAD days."""
    return ([today()] if today_times() else []) + open_dates()


def times_for(d: date) -> list[str]:
    """The slot grid of a date: today's grid loses the times that are past or too soon."""
    return today_times() if d == today() else list(TIMES)


def part_of_day(text: str) -> str | None:
    """morning / afternoon / evening that the caller asked for, in English, Hindi, Marathi or
    Hinglish. Night counts as evening (the last slot is 6:30 PM)."""
    t = (text or "").lower()
    if re.search(r"evening|night|\bshaam\b|\braat\b|शाम|रात|संध्याकाळ|सायंकाळ|रात्री", t):
        return "evening"
    if re.search(r"afternoon|\bdopahar\b|\bdupahar\b|दोपहर|दुपार", t):
        return "afternoon"
    if re.search(r"morning|\bsubah\b|\bsavere\b|सुबह|सवेरे|सकाळ", t):
        return "morning"
    return None


def in_part(times: list[str], part: str | None) -> list[str]:
    if part not in PARTS:
        return list(times)
    lo, hi = PARTS[part]
    return [t for t in times if lo <= t <= hi]


_WEEKDAYS = {
    0: r"monday|\bsomvar\b|सोमवार", 1: r"tuesday|\bmangalvar\b|मंगळवार|मंगलवार", 2: r"wednesday|\bbudhvar\b|बुधवार",
    3: r"thursday|\bguruvar\b|\bvrihaspativar\b|गुरुवार|गुरूवार|बृहस्पतिवार", 4: r"friday|\bshukravar\b|शुक्रवार",
    5: r"saturday|\bshanivar\b|शनिवार|शनीवार", 6: r"sunday|\bravivar\b|रविवार",
}


def date_from_words(text: str, now: date | None = None) -> date | None:
    """The date the caller's own words point at, in India time: today, tomorrow, a weekday name
    (the next one, including today only for "today"), or "this weekend" (the coming Saturday).
    None when the words name no day."""
    t = (text or "").lower()
    base = now or today()
    if re.search(r"day after tomorrow|परसों|परवा|\bparso\b", t):
        return base + timedelta(days=2)
    if re.search(r"\btoday\b|\baaj\b|आज|\baaj ?hi\b", t):
        return base
    if re.search(r"tomorrow|\bkal\b|कल|उद्या|\budya\b", t):
        return base + timedelta(days=1)
    for wd, rx in _WEEKDAYS.items():
        if re.search(rx, t):
            ahead = (wd - base.weekday()) % 7 or 7
            return base + timedelta(days=ahead)
    if re.search(r"weekend|वीकेंड|वीकएंड|शनिवार-रविवार", t):
        return base + timedelta(days=(5 - base.weekday()) % 7 or 7)
    return None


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
    return d if d in bookable_dates() else None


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
    if ap is None and (1 <= h <= 7):  # "3 baje" or "6 baje" almost always means the afternoon or evening here
        h += 12
    t = f"{h:02d}:{mins:02d}"
    return t if t in TIMES else None


_DIGIT_WORDS = {
    # English, romanised Hindi and Marathi, Devanagari Hindi and Marathi
    "zero": 0, "oh": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "shunya": 0, "shoonya": 0, "ek": 1, "do": 2, "don": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5,
    "paach": 5, "chhe": 6, "chhah": 6, "che": 6, "saha": 6, "saat": 7, "sat": 7, "aath": 8, "ath": 8, "nau": 9, "nav": 9, "nine": 9,
    "शून्य": 0, "जीरो": 0, "ज़ीरो": 0, "एक": 1, "दो": 2, "दोन": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "पाच": 5,
    "छह": 6, "छः": 6, "छे": 6, "सहा": 6, "सात": 7, "आठ": 8, "नौ": 9, "नऊ": 9,
}
_REPEAT = {"double": 2, "triple": 3, "डबल": 2, "ट्रिपल": 3, "दुहेरी": 2}
_SEP = re.compile(r"[\s,.;:।\-()/|_]+")


def phone_runs(text: str) -> list[str]:
    """Digit runs of 8+ digits in what the caller said: digits typed or spoken in any grouping
    (spaces, dashes, commas, "98201 45 6 7 8"), Devanagari digits, and digits said as words
    ("nine eight two zero", "double eight"). Dates (2026-12-07) and the helpline are not phone
    numbers."""
    t = text.translate(_DEV)
    t = re.sub(r"\b\d{4}-\d{2}-\d{2}\b|1800[\s-]?\d{3}[\s-]?\d{4}", " ", t)
    runs, cur, num, repeat = [], "", "", 1  # cur: digits and digit words; num: typed digits only
    def flush():
        for r in (cur, num):
            if len(r) >= 8 and r not in runs:
                runs.append(r)
    for tok in _SEP.split(t):
        low = tok.lower().lstrip("+")
        if low.isdigit():
            cur += low * repeat
            num += low
            repeat = 1
        elif low in _DIGIT_WORDS:
            cur += str(_DIGIT_WORDS[low]) * repeat
            repeat = 1
            if len(num) >= 8 and num not in runs:
                runs.append(num)
            num = ""  # a word between numbers ends the typed-digits run
        elif low in _REPEAT:
            repeat = _REPEAT[low]
        else:
            flush()
            cur, num, repeat = "", "", 1
    flush()
    return runs


def norm_phone(phone: str) -> str | None:
    """A valid Indian mobile number from digits in any grouping (+91 or 0 prefix dropped), or None."""
    for cand in [re.sub(r"\D", "", phone.translate(_DEV))] + phone_runs(phone):
        digits = cand
        if digits.startswith("91") and len(digits) == 12:
            digits = digits[2:]
        if len(digits) == 11 and digits.startswith("0"):
            digits = digits[1:]
        if re.fullmatch(r"[6-9]\d{9}", digits):
            return digits
    return None


_DEV = {ord(c): str(i) for i, c in enumerate("०१२३४५६७८९")}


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
