from livekit.agents import RunContext, function_tool

from . import results as R
from . import slots
from .base import CallState
from .booking_flow import (
    centre_gate, check_availability, confirm_booking, discard_pending_booking, find_centres, prepare,
)

NAME = "service"
INSTRUCTIONS = """
Service booking: collect car model, service type (free service, paid periodic service, or
repair / inspection with a short description), city, date, time, name and mobile. Ask for the
registration number once; if the customer does not have it handy, pass "unknown" and say they
can give it at the workshop. If the customer just described a fault, it is a repair /
inspection: do not ask the type again. Use find_centres to offer workshops, then check_service_slots before offering times, then prepare_service_booking,
read back, and confirm_booking only after a clear yes. If the caller already named a workshop, use it and do not offer the list; offer the list only when they have not named one, and never choose for them.
Pickup and drop: Maruti Suzuki offers a pickup and drop service for service visits. If the caller cannot
bring the car, or asks for pickup or drop, book it yourself: ask for the pickup address and pass
pickup_drop="pickup and drop" and pickup_address. Say the workshop confirms pickup availability for the
address. Do not hand this to a human. Say any service-visit details only after prepare_service_booking.
"""


@function_tool
async def check_service_slots(
    context: RunContext[CallState], city: str, date: str, centre: str = "", time: str = ""
) -> str:
    """Free workshop slots at a centre for a date.

    Args:
        city: one of the bookable cities listed in your instructions
        date: YYYY-MM-DD
        centre: workshop name the CALLER chose from find_centres; never guess or fill it in yourself
        time: the time the customer asked for, HH:MM 24h (e.g. "2 baje" in the day = 14:00); empty if none
    """
    return await check_availability(context.userdata, "service", city, date, centre, time)


@function_tool
async def prepare_service_booking(
    context: RunContext[CallState],
    car_model: str,
    registration_number: str,
    service_type: str,
    city: str,
    date: str,
    time: str,
    customer_name: str,
    mobile_number: str,
    problem_description: str = "",
    centre: str = "",
    pickup_drop: str = "",
    pickup_address: str = "",
) -> str:
    """Validate a service booking and get the read-back text.

    Args:
        car_model: any Maruti model the customer owns
        registration_number: e.g. MH 12 AB 1234
        service_type: free service | paid periodic service | repair / inspection
        city: one of the bookable cities listed in your instructions
        date: YYYY-MM-DD
        time: HH:MM in 24h
        customer_name: as the customer said it; the code writes it in English letters for the database, so do not translate or re-spell it
        mobile_number: 10 digits
        problem_description: short note in English (translate what the caller said), required for repair / inspection
        pickup_drop: "pickup and drop" when the caller wants the car collected and returned; else leave empty
        pickup_address: where to collect the car, as the caller said it; written in English letters (needed with pickup and drop)
        centre: workshop name the CALLER chose from find_centres; never guess or fill it in yourself
    """
    import re

    problem_description = slots.clean(problem_description)
    pickup = bool(slots.clean(pickup_drop)) and slots.clean(pickup_drop).lower() not in ("no", "none", "false")
    pickup_address = slots.clean(pickup_address)
    errs = []
    if pickup and not pickup_address:
        errs.append("the pickup address is needed for pickup and drop")
    reg_raw = slots.clean(registration_number)
    reg = re.sub(r"[^A-Z0-9]", "", reg_raw.upper())
    if reg_raw.lower() in {"", "unknown", "not known", "pata nahi"}:
        reg = "UNKNOWN"
    elif not re.fullmatch(r"[A-Z]{2}\d{1,2}[A-Z]{0,3}\d{1,4}|\d{2}BH\d{4}[A-Z]{1,2}", reg) or (
            reg[:2].isalpha() and reg[:2] not in slots.STATE_CODES):
        errs.append("registration number looks invalid (e.g. MH 12 AB 1234)")
    st = service_type.strip().lower()
    st = next((x for x in slots.SERVICE_TYPES if x.split()[0] in st), None)
    if not st:
        errs.append(f"service type must be one of {slots.SERVICE_TYPES}")
    if st == "repair / inspection" and not problem_description.strip():
        errs.append("a short problem description is needed for repairs")
    c = slots.norm_city(city) or errs.append(f"city must be one of {slots.CITIES}")
    ctr = None
    if c:
        ctr, need = await centre_gate(context.userdata, c, centre, "workshop")
        if need:
            return need
    d = slots.norm_date(date) or errs.append("date must be today (if a slot is left) or one of the next 7 days")
    t = slots.norm_time(time) or errs.append("time must be every 30 minutes, 9:30 AM to 6:30 PM")
    p = slots.norm_phone(mobile_number) or errs.append("mobile number must be 10 digits starting 6-9")
    if not customer_name.strip() or not car_model.strip():
        errs.append("name and car model are needed")
    if errs:
        return R.text("INVALID", R.VALIDATION_FAILURE, "Ask the customer to fix: " + "; ".join(errs))
    record = {
        "kind": "service",
        "booking_id": slots.new_booking_id("SV"),
        "car_model": f"{car_model.strip()} ({reg})", "location": slots.location_key(c, ctr), "date": d.isoformat(),
        "time": t, "name": customer_name.strip(), "phone": p,
        "details": st + (f": {problem_description.strip()}" if problem_description.strip() else "")
                   + (f" | Pickup and drop requested from: {pickup_address[:120]}" if pickup else ""),
    }
    record["readback"] = (
        f"{st.capitalize()} for your {car_model.strip()}, {"registration to be given at the workshop" if reg == "UNKNOWN" else "registration " + " ".join(reg)}, at our {ctr} "
        f"workshop in {c} on {slots.pretty_date(record['date'])} at {slots.pretty_time(t)}, for "
        f"{record['name']}, mobile {slots.spoken_phone(p)}."
        + (" Pickup and drop is requested; the workshop confirms it for your address." if pickup else "")
    )
    record["title"] = "Service visit"
    record["fields"] = [["Car", f"{car_model.strip()} ({reg})"], ["Service", record["details"]],
                        ["Workshop", f"{ctr}, {c}"], ["Date", slots.pretty_date(record["date"])],
                        ["Time", slots.pretty_time(t)], ["Name", record["name"]], ["Mobile", f"{p[:5]} {p[5:]}"]]
    if pickup:
        record["fields"].append(["Pickup and drop", pickup_address[:80]])
    return await prepare(context.userdata, record)


TOOLS = [find_centres, check_service_slots, prepare_service_booking, confirm_booking, discard_pending_booking]
