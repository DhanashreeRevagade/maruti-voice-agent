"""New car purchase enquiry: the shortest path from "I want to buy a car" to a dealer meeting.

Efficient by design: only 4 things are required (model, city, name, mobile) plus how they want
to continue (showroom visit at a slot, or a sales callback). Fuel, transmission, budget, finance
and exchange are optional and captured only if the caller mentions them. Only the official starting ex-showroom price is quoted, never on-road prices or offers.
Same rules as other bookings: read-back, yes, idempotent confirm. Bookings are SIMULATED.
"""

import re

from livekit.agents import RunContext, function_tool

from . import results as R
from . import slots
from .base import CallState
from .booking_flow import centre_gate, check_availability, confirm_booking, discard_pending_booking, find_centres, prepare

NAME = "new_car"
INSTRUCTIONS = """
New car purchase: be quick. Required: car model, city, name, mobile, and whether they want a
showroom visit (pick a slot with check_new_car_visit_slots) or a sales callback. Ask only for
what is missing, two items at a time. Fuel, transmission, budget, finance and exchange are
optional: note them only if the caller mentions them. Use search_faq for model facts and the
official starting ex-showroom price only; never quote on-road prices or offers. Then prepare_new_car_booking, read back, confirm_booking after a yes.
The showroom is optional: if the caller gives date and time but no showroom, check slots at once with
the centre left empty (the city's first centre) and say which showroom it is; do not ask first.
A sales callback has no time slot: never check slots for it, the sales team calls within one
working day. Explain it simply: "a person from the showroom will call you". Leave optional
fields empty rather than writing null.
"""


@function_tool
async def check_new_car_visit_slots(
    context: RunContext[CallState], city: str, date: str, centre: str = "", time: str = ""
) -> str:
    """Free showroom visit slots for a new car purchase discussion.

    Args:
        city: one of the bookable cities listed in your instructions
        date: YYYY-MM-DD
        centre: showroom from find_centres; empty = the city's first centre
        time: the time the customer asked for, HH:MM 24h (e.g. "2 baje" in the day = 14:00); empty if none
    """
    last = (context.userdata.said[-1] if context.userdata.said else "").lower()
    if re.search(r"call ?back|callback|कॉल ?बैक|फ़?ोन करे|call kare|call kar", last) and not re.search(
            r"visit|showroom|शोरूम|विज़िट|विजिट", last):
        return R.text("NO_SLOT_FOR_CALLBACK", R.VALIDATION_FAILURE,
                      "A sales callback has no time slot. Do not check slots. Call prepare_new_car_booking now with "
                      "contact_mode 'callback' and the name and number already given.")
    return await check_availability(context.userdata, "new_car", city, date, centre, time)


@function_tool
async def prepare_new_car_booking(
    context: RunContext[CallState],
    car_model: str,
    city: str,
    customer_name: str,
    mobile_number: str,
    contact_mode: str,
    date: str = "",
    time: str = "",
    centre: str = "",
    fuel: str = "",
    transmission: str = "",
    budget: str = "",
    finance: str = "",
    exchange: str = "",
) -> str:
    """Validate a new car purchase booking (showroom visit or sales callback) and get the read-back.

    Args:
        car_model: e.g. Swift, Brezza, Grand Vitara
        city: one of the bookable cities listed in your instructions
        customer_name: as the customer said it; the code writes it in English letters for the database, so do not translate or re-spell it
        mobile_number: 10 digits
        contact_mode: "showroom visit" or "callback"
        date: YYYY-MM-DD, required for a showroom visit
        time: HH:MM 24h, required for a showroom visit
        centre: showroom the CALLER chose (required for a visit; leave empty for a callback)
        fuel: optional, e.g. petrol, CNG, hybrid
        transmission: optional, manual or automatic
        budget: optional, in English, e.g. "under 8 lakh"
        finance: optional, in English, e.g. "wants a loan" / "cash"
        exchange: optional, old car to exchange, in English
    """
    date, time, centre, fuel, transmission, budget, finance, exchange = (
        slots.clean(x) for x in (date, time, centre, fuel, transmission, budget, finance, exchange))
    errs = []
    m = slots.norm_model(car_model) or errs.append(f"model must be one of {slots.TEST_DRIVE_MODELS}")
    c = slots.norm_city(city) or errs.append(f"city must be one of {slots.CITIES}")
    ctr = None
    is_visit = "visit" in contact_mode.lower() or "showroom" in contact_mode.lower()
    if c and not is_visit and not centre.strip():
        ctr = slots.CENTRES[c][0]  # a callback needs no showroom: the city's sales team calls back
    elif c:
        ctr, need = await centre_gate(context.userdata, c, centre, "showroom")
        if need:
            return need
    p = slots.norm_phone(mobile_number) or errs.append("mobile number must be 10 digits starting 6-9")
    if not customer_name.strip():
        errs.append("customer name is missing")
    mode = "callback" if "call" in contact_mode.lower() else "visit" if "visit" in contact_mode.lower() or "showroom" in contact_mode.lower() else None
    if not mode:
        errs.append("ask: showroom visit or a sales callback?")
    d = t = None
    if mode == "visit":
        d = slots.norm_date(date) or errs.append("visit date must be today (if a slot is left) or one of the next 7 days")
        t = slots.norm_time(time) or errs.append("visit time must be every 30 minutes, 9:30 AM to 6:30 PM")
    if errs:
        return R.text("INVALID", R.VALIDATION_FAILURE, "Ask the customer to fix: " + "; ".join(errs))

    prefs = [f"{k}: {v.strip()}" for k, v in
             (("fuel", fuel), ("transmission", transmission), ("budget", budget), ("finance", finance), ("exchange", exchange))
             if v.strip()]
    booking_id = slots.new_booking_id("NC")
    if mode == "visit":
        date_s, time_s = d.isoformat(), t
        when = f"a showroom visit at {ctr}, {c} on {slots.pretty_date(date_s)} at {slots.pretty_time(t)}"
    else:  # a callback has no slot: the Time column says so in words, with the request time
        from datetime import datetime as _dt

        date_s, time_s = slots.today().isoformat(), f"Callback - requested {_dt.now(slots.IST):%H:%M}"
        when = f"a call back from the {ctr}, {c} sales team within 1 working day"
    record = {
        "kind": "new_car", "booking_id": booking_id, "car_model": m,
        "location": slots.location_key(c, ctr), "date": date_s, "time": time_s,
        "name": customer_name.strip(), "phone": p,
        "details": "; ".join([f"mode: {mode}"] + prefs),
    }
    extra = f" Noted: {', '.join(prefs)}." if prefs else ""
    record["readback"] = (
        f"New {m} purchase enquiry for {record['name']}, mobile {slots.spoken_phone(p)}: {when}.{extra}"
    )
    record["title"] = "Showroom visit" if mode == "visit" else "Sales callback"
    record["fields"] = [["Car", m], ["Showroom", f"{ctr}, {c}"]]
    if mode == "visit":
        record["fields"] += [["Date", slots.pretty_date(date_s)], ["Time", slots.pretty_time(t)]]
    else:
        record["fields"] += [["When", "Call back within 1 working day"]]
    record["fields"] += [["Name", record["name"]], ["Mobile", f"{p[:5]} {p[5:]}"]] + [
        [x.split(": ", 1)[0].capitalize(), x.split(": ", 1)[1]] for x in prefs]
    return await prepare(context.userdata, record)


TOOLS = [find_centres, check_new_car_visit_slots, prepare_new_car_booking, confirm_booking, discard_pending_booking]
