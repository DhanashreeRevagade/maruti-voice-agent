"""Every place that tells the model or the caller the slot hours must match the real schedule in slots.py.

Added 10 Dec 2026: the schedule moved to 9:30 AM - 6:30 PM on all seven days (7 Dec), but the knowledge
base still said "9:30 AM to 5:30 PM, Monday to Saturday" and four validation messages said "to 5:30 PM".
"""

from pathlib import Path

from agent.usecases import slots

ROOT = Path(__file__).resolve().parent.parent


def _label(t: str) -> str:
    h, m = map(int, t.split(":"))
    return f"{(h - 1) % 12 + 1}:{m:02d} {'AM' if h < 12 else 'PM'}"


def test_schedule_is_930_to_1830_every_day():
    assert slots.TIMES[0] == "09:30" and slots.TIMES[-1] == "18:30"


def test_every_hours_message_matches_the_schedule():
    span = f"{_label(slots.TIMES[0])} to {_label(slots.TIMES[-1])}"  # "9:30 AM to 6:30 PM"
    files = [ROOT / "agent" / "knowledge" / "maruti_faq.md", *sorted((ROOT / "agent" / "usecases").glob("*.py"))]
    for f in files:
        text = f.read_text(encoding="utf-8")
        assert "5:30 PM" not in text, f"{f.name} still says 5:30 PM"
        assert "Monday to Saturday" not in text, f"{f.name} still says Monday to Saturday"
    kb = (ROOT / "agent" / "knowledge" / "maruti_faq.md").read_text(encoding="utf-8")
    assert span in kb and "Sundays included" in kb
