"""Change or cancel an existing booking: find it -> prepare the change -> read back -> yes -> apply.

Enforced in code, not in the prompt:
- A booking is found only by the caller's own mobile number, and the name must match the name
  on the booking (when both are in the same script). Booking references are never needed or read out.
- If the caller says the booking is someone else's (a friend, relative...), the look-up is refused.
- One call may look up at most 2 different mobile numbers, and once a number is known in this
  call (from a booking made in it), other numbers are refused. This stops someone browsing
  other people's bookings by guessing numbers.
- The store itself refuses a change when the phone does not match the booking.
- Rows are never deleted: the old row is marked Cancelled or "Rescheduled to <new id>", so the
  history stays in the sheet.
- A new time is checked for availability before the read-back and again when saving.
- Nothing changes until the caller says yes to the read-back (same rule as new bookings).
"""

from __future__ import annotations

import asyncio
import re
import unicodedata

from livekit.agents import RunContext, function_tool

from . import results as R
from . import slots
from .base import CallState
from .booking_flow import LOOKUP_TIMEOUT_S, SAVE_TIMEOUT_S, free_times

NAME = "manage_booking"
INSTRUCTIONS = """
Change or cancel a booking: when a customer wants to reschedule, change details of, or cancel a
booking they already made, call find_my_bookings with their mobile number and name (reuse them if
already known in this call; never ask for a booking ID). Describe the bookings found by type, car,
place, day and time, never by reference. If the caller already said what to change, call
prepare_booking_change in the same turn as find_my_bookings. Otherwise call prepare_booking_change with the booking number
and what changes (for a new date or time, check it is free first if the customer has not chosen
one), read back the change in one sentence, ask "Shall I go ahead?", and call
confirm_booking_change only after a clear yes. A customer can only change their OWN bookings: if
they ask to change or cancel someone else's booking (a friend, relative or any other number),
politely refuse and say that person can call themselves; offer a human agent if needed.
"""

# The caller says the booking belongs to someone else: refused in code, whatever the model decides
THIRD_PARTY = re.compile(
    r"\b(friend|brother|sister|wife|husband|father|mother|dad|mom|son|daughter|colleague|boss|neighbou?r|relative|cousin)\b"
    r"|\bfor (him|her|them)\b|\b(his|her) (booking|number|test drive|service|name)\b"
    r"|\b(dost|bhai|behen|bahan|patni|pati)\b|दोस्त|भाई|बहन|पत्नी|पति|उसकी|उसका|उनकी|उनका",
    re.I,
)

KIND_LABEL = {"test_drive": "Test drive", "service": "Service visit", "new_car": "Showroom visit"}
MAX_LOOKUP_NUMBERS = 2


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").lower()
    return re.sub(r"[^\wऀ-ॿ ]", "", "".join(c for c in s if not unicodedata.combining(c))).strip()


def _script(s: str) -> str:
    return "dev" if any(0x0900 <= ord(c) <= 0x097F for c in s) else "lat"


def name_matches(given: str, on_booking: str) -> bool:
    """Loose match: any word in common. Names in different scripts (आशा / Asha) can't be compared
    here, so the mobile number alone decides; a real deployment would add caller ID or an OTP."""
    g, b = _fold(given), _fold(on_booking)
    if not g or not b:
        return False
    if _script(g) != _script(b):
        return True
    return bool(set(g.split()) & set(b.split()))


def describe(b: dict) -> str:
    kind = KIND_LABEL.get(b.get("kind", ""), "Booking")
    t = str(b.get("time", ""))
    when = (f"{slots.pretty_date(b['date'])}" + ("" if t.lower().startswith("callback") else f" at {slots.pretty_time(t)}")
            if b.get("date") else "")
    car = str(b.get("car_model", "")).split(" (")[0]
    city, _, centre = str(b.get("location", "")).partition(" - ")
    place = f"{centre}, {city}" if centre else city
    return ", ".join(x for x in (kind, car, place, when) if x)


@function_tool
async def find_my_bookings(context: RunContext[CallState], mobile_number: str, customer_name: str) -> str:
    """Find the caller's own active bookings, to change or cancel one.

    Args:
        mobile_number: the caller's 10-digit mobile number used for the booking
        customer_name: the caller's name exactly as they said it
    """
    s = context.userdata
    p = slots.norm_phone(mobile_number)
    if not p:
        return R.text("INVALID", R.VALIDATION_FAILURE, "Ask for the 10-digit mobile number used for the booking.")
    if not customer_name.strip():
        return R.text("INVALID", R.VALIDATION_FAILURE, "Ask for the name on the booking.")
    if THIRD_PARTY.search(s.last_user_text or ""):
        return R.text("NOT_ALLOWED", R.VALIDATION_FAILURE,
                      "The caller says this booking belongs to someone else. Bookings can only be changed by the "
                      "person who made them. Politely refuse, say that person can call themselves, and offer a "
                      "human agent. Reveal nothing about the booking.")
    if s.customer_phone and p != s.customer_phone and s.bookings:
        return R.text("NOT_ALLOWED", R.VALIDATION_FAILURE,
                      "This number is different from the one this caller booked with in this call. Bookings can "
                      "only be changed by the person who made them. Politely refuse; offer a human agent.")
    if p not in s.lookup_phones and len(s.lookup_phones) >= MAX_LOOKUP_NUMBERS:
        return R.text("LOOKUP_LIMIT", R.VALIDATION_FAILURE,
                      "Too many different numbers tried in this call. Do not search again; offer a human agent.")
    s.lookup_phones.add(p)
    await R.working(s, "Finding your bookings")
    try:
        found = await asyncio.wait_for(s.store.find_bookings(p), SAVE_TIMEOUT_S)
    except Exception:  # noqa: BLE001
        return R.text("LOOKUP_UNAVAILABLE", R.SERVICE_UNAVAILABLE,
                      "Could not reach the booking system, nothing was changed. Apologise and offer a human callback.")
    mine = [b for b in found if name_matches(customer_name, str(b.get("name", "")))]
    s.found_bookings = mine
    if not mine:
        await R.emit(s, {"card": "result", "status": R.NO_RESULTS, "source": R.SRC_BOOKING,
                         "title": "No active booking found for this mobile and name", "fields": []})
        return R.text("NOT_FOUND", R.NO_RESULTS,
                      "No active booking matches this mobile number and name. Ask them to check the number "
                      "and name used when booking; do not reveal anything else.")
    s.customer_phone = p
    s.customer_name = s.customer_name or customer_name.strip()
    items = [f"{i + 1}) {describe(b)}" for i, b in enumerate(mine)]
    await R.emit(s, {"card": "centres", "status": R.SUCCESS, "source": R.SRC_BOOKING,
                     "title": "Your bookings", "items": [describe(b) for b in mine]})
    return R.text("FOUND", R.SUCCESS, "Active bookings for this caller (say them without numbers or references): "
                  + "; ".join(items) + ". If there is more than one and it is unclear which, ask which one. If it is clear "
                  "which booking and the caller already said what to do (cancel, or the new day / time / car), call "
                  "prepare_booking_change NOW in this same turn; do not ask 'Shall I cancel it?' or 'Do you want to "
                  "change it?' yourself, the read-back does that.")


@function_tool
async def prepare_booking_change(
    context: RunContext[CallState],
    booking_number: int,
    action: str,
    new_date: str = "",
    new_time: str = "",
    new_city: str = "",
    new_centre: str = "",
    new_car_model: str = "",
    new_details: str = "",
    reason: str = "",
) -> str:
    """Validate a change to one of the bookings from find_my_bookings and get the read-back text.

    Args:
        booking_number: 1 for the first booking listed by find_my_bookings, 2 for the second, ...
        action: cancel | reschedule | change_details
        new_date: for reschedule, YYYY-MM-DD; empty = keep the same date
        new_time: for reschedule, HH:MM 24h; empty = keep the same time
        new_city: for reschedule to another city; empty = same
        new_centre: for reschedule to another centre; empty = same
        new_car_model: for change_details (e.g. a different car for a test drive)
        new_details: for change_details (e.g. a new problem description for a service)
        reason: short reason the customer gave, if any, written in English
    """
    s = context.userdata
    if not s.found_bookings:
        return R.text("NO_BOOKING_SELECTED", R.VALIDATION_FAILURE, "Call find_my_bookings first.")
    if not 1 <= int(booking_number or 0) <= len(s.found_bookings):
        return R.text("INVALID", R.VALIDATION_FAILURE, f"Pick a booking number from 1 to {len(s.found_bookings)}.")
    b = s.found_bookings[int(booking_number) - 1]
    act = slots.clean(action).lower().replace(" ", "_")
    act = next((a for a in ("cancel", "reschedule", "change_details") if a.split("_")[0] in act), "")
    reason = slots.clean(reason)
    change = {"action": act, "booking": b, "reason": reason}
    if act == "cancel":
        change["readback"] = f"Cancel your {describe(b)}."
        change["fields"] = [["Booking", describe(b)], ["Change", "Cancel"]]
    elif act == "reschedule":
        if str(b.get("time", "")).lower().startswith("callback"):
            return R.text("INVALID", R.VALIDATION_FAILURE, "A callback has no time slot. Offer to cancel it or book a visit instead.")
        city0, centre0 = (str(b.get("location", "")).split(" - ", 1) + [""])[:2]
        c = slots.norm_city(slots.clean(new_city) or city0)
        if not c:
            return R.text("INVALID_CITY", R.VALIDATION_FAILURE, f"Available cities: {', '.join(slots.CITIES)}.")
        ctr = slots.norm_centre(c, slots.clean(new_centre) or (centre0 if c == city0 else ""))
        if not ctr:
            return R.text("INVALID_CENTRE", R.VALIDATION_FAILURE, f"Centres in {c}: {', '.join(slots.CENTRES[c])}.")
        d = slots.norm_date(slots.clean(new_date) or b.get("date", ""))
        if not d:
            days = ", ".join(f"{x.isoformat()} ({x.strftime('%a')})" for x in slots.open_dates())
            return R.text("INVALID_DATE", R.VALIDATION_FAILURE, f"Bookable dates (no Sundays): {days}.")
        t = slots.norm_time(slots.clean(new_time) or b.get("time", ""))
        if not t:
            return R.text("INVALID_TIME", R.VALIDATION_FAILURE, "Time must be every 30 minutes, 9:30 AM to 5:30 PM.")
        loc = slots.location_key(c, ctr)
        if (loc, d.isoformat(), t) == (b.get("location"), b.get("date"), b.get("time")):
            return R.text("NO_CHANGE", R.VALIDATION_FAILURE, "That is the same as the current booking. Ask what should change.")
        await R.working(s, "Checking that time is free")
        try:
            free = await asyncio.wait_for(free_times(s, b["kind"], d.isoformat(), loc), 2 * LOOKUP_TIMEOUT_S + 1)
        except Exception:  # noqa: BLE001
            return R.text("SLOTS_UNAVAILABLE", R.SERVICE_UNAVAILABLE,
                          "Could not reach the booking system. Nothing was changed. Apologise and offer a human callback.")
        if t not in free:
            offer = ", ".join(slots.pretty_time(x) for x in free[:3]) or "none on this date"
            return R.text("SLOT_TAKEN", R.SLOT_UNAVAILABLE, f"That time is not free. Free times: {offer}.")
        new = {k: b.get(k, "") for k in ("kind", "name", "phone", "car_model", "details")}
        new.update(booking_id=slots.new_booking_id(str(b.get("booking_id", "BK"))[:2] or "BK"),
                   date=d.isoformat(), time=t, location=loc, call_id=s.call_id)
        change["new"] = new
        change["readback"] = (f"Move your {describe(b)} to {ctr}, {c} on {slots.pretty_date(new['date'])} "
                              f"at {slots.pretty_time(t)}.")
        change["fields"] = [["Booking", describe(b)], ["New", f"{ctr}, {c}, {slots.pretty_date(new['date'])}, {slots.pretty_time(t)}"]]
    elif act == "change_details":
        car, det = slots.clean(new_car_model), slots.clean(new_details)
        if not car and not det:
            return R.text("INVALID", R.VALIDATION_FAILURE, "Ask what detail should change (car model or description).")
        changes = {}
        if car:
            if b.get("kind") in ("test_drive", "new_car"):
                m = slots.norm_model(car)
                if not m:
                    return R.text("INVALID_MODEL", R.VALIDATION_FAILURE,
                                  f"Test drive models: {', '.join(slots.TEST_DRIVE_MODELS)}.")
                car = m
            elif "(" in str(b.get("car_model", "")):  # keep the registration number for services
                car = f"{car} ({str(b['car_model']).split('(', 1)[1]}"
            changes["car_model"] = car
        if det:
            changes["details"] = det
        if reason:
            changes["note"] = reason
        change["changes"] = changes
        change["readback"] = (f"Update your {describe(b)}: " + ", ".join(
            f"{'car' if k == 'car_model' else 'details'} to {v}" for k, v in changes.items() if k != "note") + ".")
        change["fields"] = [["Booking", describe(b)]] + [
            ["New car" if k == "car_model" else "New details", v] for k, v in changes.items() if k != "note"]
    else:
        return R.text("INVALID", R.VALIDATION_FAILURE, "Action must be cancel, reschedule or change_details.")
    s.pending_change = change
    s.pending_change_at_turn = s.user_turns
    await R.emit(s, {"card": "summary", "status": "awaiting_confirmation", "source": "Please check this change",
                     "title": {"cancel": "Cancel booking", "reschedule": "Reschedule booking"}.get(act, "Update booking"),
                     "fields": change["fields"]})
    return R.text("READ_BACK", R.SUCCESS,
                  "Nothing is changed yet. In the customer's language, read back this change in ONE short sentence, "
                  "then ask 'Shall I go ahead?'. Call confirm_booking_change only after they say yes.\nChange: "
                  + change["readback"])


@function_tool
async def confirm_booking_change(context: RunContext[CallState]) -> str:
    """Apply the change you just read back. Call ONLY after the customer clearly said yes."""
    s = context.userdata
    ch = s.pending_change
    if not ch:
        return R.text("NO_PENDING_CHANGE", R.VALIDATION_FAILURE, "Call prepare_booking_change first.")
    if s.user_turns <= s.pending_change_at_turn:
        return R.text("NOT_CONFIRMED_YET", R.VALIDATION_FAILURE, "Read back the change and wait for the customer's yes.")
    b, act = ch["booking"], ch["action"]
    await R.working(s, "Updating your booking")
    try:
        if act == "cancel":
            await asyncio.wait_for(s.store.cancel_booking(b["booking_id"], b["phone"], ch.get("reason", "")), SAVE_TIMEOUT_S)
        elif act == "reschedule":
            await asyncio.wait_for(s.store.reschedule_booking(b["booking_id"], b["phone"], ch["new"]), SAVE_TIMEOUT_S)
        else:
            await asyncio.wait_for(s.store.update_booking(b["booking_id"], b["phone"], ch["changes"]), SAVE_TIMEOUT_S)
    except Exception as e:  # noqa: BLE001
        s.pending_change = None
        if "slot taken" in str(e):
            return R.text("SLOT_TAKEN", R.SLOT_UNAVAILABLE,
                          "Someone just took that time. Nothing was changed. Offer to check other free times.")
        try:
            await s.store.save_handoff({"call_id": s.call_id, "reason": f"Could not {act} booking {b['booking_id']}",
                                        "priority": "normal", "name": b.get("name", ""), "phone": b.get("phone", "")})
            logged = "A callback request was logged so a person can make the change."
        except Exception:  # noqa: BLE001
            logged = "Give 1800-102-1800 as the number to call."
        await R.emit(s, {"card": "result", "status": R.SERVICE_UNAVAILABLE, "source": "Booking system",
                         "title": "Not changed - the booking system did not respond", "fields": ch["fields"]})
        return R.text("CHANGE_FAILED", R.SERVICE_UNAVAILABLE,
                      f"Nothing was changed; the original booking still stands. {logged} Apologise briefly.")
    s.pending_change = None
    s.found_bookings = []
    s.changes_done += 1
    phone = b.get("phone", "")
    verb = {"cancel": "cancelled", "reschedule": "rescheduled", "change_details": "updated"}[act]
    sms = f"Maruti Suzuki: your {describe(b).lower()} has been {verb}."
    if act == "reschedule":
        n = ch["new"]
        sms += (f" New: {n['location'].partition(' - ')[2]}, {n['location'].partition(' - ')[0]}, {slots.pretty_date(n['date'])} at "
                f"{slots.pretty_time(n['time'])}. Ref {n['booking_id']}.")
    await R.emit(s, {"card": "confirmation", "status": R.SUCCESS, "source": R.SRC_BOOKING,
                     "title": f"Booking {verb}", "reference": ch.get("new", {}).get("booking_id", b["booking_id"]),
                     "fields": ch["fields"], "sms": {"to": f"xxxxxx{phone[-4:]}" if phone else "", "text": sms}})
    return R.text("CHANGED", R.SUCCESS,
                  f"The booking was {verb}. Tell the customer in one short sentence that it is done and the details "
                  "are sent to their mobile by SMS, and thank them (Thank you / धन्यवाद). Do NOT read out any reference. "
                  f"SMS text (simulated, logged): {sms}")


TOOLS = [find_my_bookings, prepare_booking_change, confirm_booking_change]
