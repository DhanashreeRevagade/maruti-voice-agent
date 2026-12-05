from livekit.agents import RunContext, function_tool

from . import results as R
from . import slots
from .base import CallState
from .booking_flow import (
    check_availability, confirm_booking, discard_pending_booking, find_centres, prepare,
)

NAME = "test_drive"
INSTRUCTIONS = """
Test drives: collect car model, city, date, time, name and 10-digit mobile number, one or
two at a time. Use find_centres to offer centres, then check_test_drive_slots before offering times. Then call
prepare_test_drive, read the details back, and call confirm_booking only after a clear yes.
"""


@function_tool
async def check_test_drive_slots(
    context: RunContext[CallState], city: str, date: str, centre: str = "", time: str = ""
) -> str:
    """Free test drive times at a centre for a date.

    Args:
        city: one of the bookable cities listed in your instructions
        date: YYYY-MM-DD
        centre: centre name from find_centres; leave empty for the city's first centre
        time: the time the customer asked for, HH:MM 24h (e.g. "2 baje" in the day = 14:00); empty if none
    """
    return await check_availability(context.userdata, "test_drive", city, date, centre, time)


@function_tool
async def prepare_test_drive(
    context: RunContext[CallState],
    car_model: str,
    city: str,
    date: str,
    time: str,
    customer_name: str,
    mobile_number: str,
    centre: str = "",
) -> str:
    """Validate a test drive booking and get the read-back text.

    Args:
        car_model: e.g. Swift, Brezza, Grand Vitara
        city: one of the bookable cities listed in your instructions
        date: YYYY-MM-DD
        time: HH:MM in 24h, e.g. 15:00
        customer_name: exactly as the customer said it; Devanagari if they said it in Hindi; never re-spell
        mobile_number: 10 digits
        centre: centre name from find_centres; empty = the city's first centre
    """
    errs = []
    m = slots.norm_model(car_model) or errs.append(f"model must be one of {slots.TEST_DRIVE_MODELS}")
    c = slots.norm_city(city) or errs.append(f"city must be one of {slots.CITIES}")
    ctr = None
    if c:
        ctr = slots.norm_centre(c, centre) or errs.append(f"centre must be one of {slots.CENTRES[c]}")
    d = slots.norm_date(date) or errs.append("date must be one of the next 7 days, not Sunday")
    t = slots.norm_time(time) or errs.append("time must be every 30 minutes, 9:30 AM to 5:30 PM")
    p = slots.norm_phone(mobile_number) or errs.append("mobile number must be 10 digits starting 6-9")
    if not customer_name.strip():
        errs.append("customer name is missing")
    if errs:
        return R.text("INVALID", R.VALIDATION_FAILURE, "Ask the customer to fix: " + "; ".join(errs))
    record = {
        "kind": "test_drive",
        "booking_id": slots.new_booking_id("TD"),
        "car_model": m, "location": slots.location_key(c, ctr), "date": d.isoformat(), "time": t,
        "name": customer_name.strip(), "phone": p, "details": "",
    }
    record["readback"] = (
        f"Test drive of {m} at the {ctr} centre in {c} on {slots.pretty_date(record['date'])} at {slots.pretty_time(t)}, "
        f"for {record['name']}, mobile {slots.spoken_phone(p)}."
    )
    record["title"] = "Test drive"
    record["fields"] = [["Car", m], ["Centre", f"{ctr}, {c}"], ["Date", slots.pretty_date(record["date"])],
                        ["Time", slots.pretty_time(t)], ["Name", record["name"]], ["Mobile", f"{p[:5]} {p[5:]}"]]
    return await prepare(context.userdata, record)


TOOLS = [find_centres, check_test_drive_slots, prepare_test_drive, confirm_booking, discard_pending_booking]
