"""Shared two-step booking flow: prepare -> read back -> customer says yes -> confirm.

The "yes" step is enforced in code: confirm_booking refuses unless a booking
was prepared AND the customer has spoken at least once since it was read back.
"""

from __future__ import annotations

from datetime import datetime

from livekit.agents import RunContext, function_tool

from . import slots
from .base import CallState


async def free_times(state: CallState, kind: str, d: str, city: str) -> list[str]:
    taken = await state.store.taken_slots(kind, d, city)
    return [t for t in slots.TIMES if t not in taken]


async def check_availability(state: CallState, kind: str, city: str, date_iso: str) -> str:
    c = slots.norm_city(city)
    if not c:
        return f"INVALID_CITY. Available cities: {', '.join(slots.CITIES)}."
    d = slots.norm_date(date_iso)
    if not d:
        days = ", ".join(f"{x.isoformat()} ({x.strftime('%a')})" for x in slots.open_dates())
        return f"INVALID_DATE. Bookable dates (no Sundays): {days}."
    free = await free_times(state, kind, d.isoformat(), c)
    if not free:
        return f"FULL. No free slots in {c} on {d.isoformat()}. Offer another date."
    return f"Free slots in {c} on {slots.pretty_date(d.isoformat())}: " + ", ".join(
        slots.pretty_time(t) for t in free
    )


async def prepare(state: CallState, record: dict) -> str:
    """Validate a booking and park it as pending. Returns the read-back script or an error."""
    if len(state.bookings) >= 3:
        return "LIMIT. This call already has 3 bookings. Offer a human agent for more."
    free = await free_times(state, record["kind"], record["date"], record["location"])
    if record["time"] not in free:
        return "SLOT_TAKEN. That time is not free. Call the availability tool and offer free times."
    state.pending = record
    state.pending_at_turn = state.user_turns
    return (
        "READ_BACK. It is NOT booked yet. In the customer's language, read back every detail "
        "below including the full mobile number, then ask 'Shall I book it?'. Call "
        "confirm_booking only after they say yes.\nDetails: " + record["readback"]
    )


@function_tool
async def confirm_booking(context: RunContext[CallState]) -> str:
    """Save the booking you just read back. Call ONLY after the customer clearly said yes."""
    s = context.userdata
    if not s.pending:
        return "NO_PENDING_BOOKING. Collect the details and call the prepare tool first."
    if s.user_turns <= s.pending_at_turn:
        return "NOT_CONFIRMED_YET. Read back the details and wait for the customer's yes."
    rec = dict(s.pending)
    rec.pop("readback", None)
    rec["call_id"] = s.call_id
    rec["booked_at"] = datetime.now(slots.IST).isoformat(timespec="seconds")
    try:
        await s.store.save_booking(rec)
    except Exception as e:  # noqa: BLE001
        if "slot taken" in str(e):
            s.pending = None
            return "SLOT_TAKEN. Someone just took that slot. Apologise and offer other free times."
        return "SAVE_FAILED. Apologise, say the system is busy, and offer a human callback."
    s.bookings.append(rec["booking_id"])
    s.pending = None
    spelled = " ".join(rec["booking_id"].replace("-", " "))
    return f"BOOKED. Booking ID {rec['booking_id']} (say it as: {spelled}). Tell the customer it is confirmed."


@function_tool
async def discard_pending_booking(context: RunContext[CallState]) -> str:
    """Drop the booking being read back, when the customer says no or wants to change details."""
    context.userdata.pending = None
    return "Discarded. Ask what they would like to change."
