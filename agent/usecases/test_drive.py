from livekit.agents import RunContext, function_tool

from . import results as R
from . import slots
from .base import CallState
from .booking_flow import (
    centre_gate, check_availability, confirm_booking, discard_pending_booking, find_centres, prepare,
)

NAME = "test_drive"
INSTRUCTIONS = """
Test drives: collect car model, city, date, time, name and 10-digit mobile number, one or
two at a time. If the caller already named a centre use it; only when they have not, use find_centres to offer the centres and let them pick. Then check_test_drive_slots (pass car_model, so
it confirms that model is available at that centre) before offering times. Then call
prepare_test_drive, read the details back, and call confirm_booking only after a clear yes.
Tell the caller which showroom network (Arena or NEXA) the car is at, once. If they are unsure
which car to drive or ask about it, give two or three verified facts with get_model_details
(or compare two cars with compare_models), then return to the booking. Never choose a car for them.
"""


@function_tool
async def check_test_drive_slots(
    context: RunContext[CallState], city: str, date: str, centre: str = "", time: str = "", car_model: str = ""
) -> str:
    """Free test drive times at a centre for a date, and whether the car is available there.

    Args:
        city: one of the bookable cities listed in your instructions
        date: YYYY-MM-DD
        centre: centre name the CALLER chose from find_centres; never guess or fill it in yourself
        time: the time the customer asked for, HH:MM 24h (e.g. "2 baje" in the day = 14:00); empty if none
        car_model: the model they want to drive, so availability of that model at the centre is confirmed
    """
    m = slots.norm_model(car_model) if car_model else None
    c = slots.norm_city(city)
    ctr = slots.norm_centre(c, slots.clean(centre)) if c else None
    if c and not ctr:
        return await check_availability(context.userdata, "test_drive", city, date, centre, time)  # asks for the centre
    if m and c and ctr and not slots.model_at_centre(m, c, ctr):
        others = slots.centres_with_model(m, c)
        return R.text("MODEL_NOT_AT_CENTRE", R.NO_RESULTS,
                      f"The {m} demo car is not available at {ctr}, {c}. "
                      + (f"Centres in {c} that have it: {', '.join(others)}. Offer one of these."
                         if others else f"No centre in {c} has it. Offer another city or a human callback."))
    out = await check_availability(context.userdata, "test_drive", city, date, centre, time)
    if m and out.startswith(("SLOTS", "FULL")):
        out += (f" The {m} is sold through {slots.model_network(m)} and a demo car is available at "
                f"{ctr or 'this centre'}; the dealer confirms the demo car on the day.")
    return out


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
        customer_name: as the customer said it; the code writes it in English letters for the database, so do not translate or re-spell it
        mobile_number: 10 digits
        centre: centre name the CALLER chose from find_centres; never guess or fill it in yourself
    """
    errs = []
    m = slots.norm_model(car_model) or errs.append(f"model must be one of {slots.TEST_DRIVE_MODELS}")
    c = slots.norm_city(city) or errs.append(f"city must be one of {slots.CITIES}")
    ctr = None
    if c:
        ctr, need = await centre_gate(context.userdata, c, centre)
        if need:
            return need
    if m and c and ctr and not slots.model_at_centre(m, c, ctr):
        errs.append(f"the {m} demo car is not at {ctr}; centres with it: {', '.join(slots.centres_with_model(m, c)) or 'none in this city'}")
    d = slots.norm_date(date) or errs.append("date must be today (if a slot is left) or one of the next 7 days")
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
        "name": customer_name.strip(), "phone": p, "details": f"{slots.model_network(m)} showroom",
    }
    record["readback"] = (
        f"Test drive of the {m} from the {slots.model_network(m)} showroom, at the {ctr} centre in {c} on {slots.pretty_date(record['date'])} at {slots.pretty_time(t)}, "
        f"for {record['name']}, mobile {slots.spoken_phone(p)}."
    )
    record["title"] = "Test drive"
    record["fields"] = [["Car", f"{m} ({slots.model_network(m)})"], ["Centre", f"{ctr}, {c}"], ["Date", slots.pretty_date(record["date"])],
                        ["Time", slots.pretty_time(t)], ["Name", record["name"]], ["Mobile", f"{p[:5]} {p[5:]}"]]
    return await prepare(context.userdata, record)


TOOLS = [find_centres, check_test_drive_slots, prepare_test_drive, confirm_booking, discard_pending_booking]
