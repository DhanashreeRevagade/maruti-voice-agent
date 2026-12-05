"""Shared booking flow: find centre -> check slots -> prepare -> read back -> yes -> confirm.

Enforced in code, not in the prompt:
- confirm_booking refuses unless a booking was prepared AND the caller spoke since the read-back.
- Idempotent: confirming (or re-requesting) the same booking twice returns the SAME booking id,
  never a second row. The id is generated once at prepare time and reused on every retry.
- If the sheet is down: one quick retry, then the caller is told honestly; after a second failed
  confirm the callback request is logged for a human instead of looping.
"""

from __future__ import annotations

import asyncio
from datetime import datetime

from livekit.agents import RunContext, function_tool

from . import slots
from .base import CallState

SAVE_TIMEOUT_S = 8.0


def booking_key(r: dict) -> str:
    time_part = "callback" if str(r["time"]).startswith("callback") else r["time"]
    return "|".join(str(x) for x in (r["kind"], r["date"], time_part, r["location"], r["phone"]))


async def free_times(state: CallState, kind: str, d: str, location: str) -> list[str]:
    taken = await state.store.taken_slots(kind, d, location)
    return [t for t in slots.TIMES if t not in taken]


@function_tool
async def find_centres(context: RunContext[CallState], city: str) -> str:
    """List the demo centres available in a city (test drive showrooms and service workshops).

    Args:
        city: one of Mumbai, Delhi, Bengaluru, Pune
    """
    c = slots.norm_city(city)
    if not c:
        return f"INVALID_CITY. Available cities: {', '.join(slots.CITIES)}."
    return f"Demo centres in {c}: " + ", ".join(slots.CENTRES[c]) + ". (Simulated demo centres.)"


async def check_availability(state: CallState, kind: str, city: str, date_iso: str, centre: str) -> str:
    c = slots.norm_city(city)
    if not c:
        return f"INVALID_CITY. Available cities: {', '.join(slots.CITIES)}."
    ctr = slots.norm_centre(c, centre)
    if not ctr:
        return f"INVALID_CENTRE. Centres in {c}: {', '.join(slots.CENTRES[c])}."
    d = slots.norm_date(date_iso)
    if not d:
        days = ", ".join(f"{x.isoformat()} ({x.strftime('%a')})" for x in slots.open_dates())
        return f"INVALID_DATE. Bookable dates (no Sundays): {days}."
    try:
        free = await asyncio.wait_for(
            free_times(state, kind, d.isoformat(), slots.location_key(c, ctr)), SAVE_TIMEOUT_S
        )
    except Exception:  # noqa: BLE001
        return "SLOTS_UNAVAILABLE. The booking system is slow right now. Apologise and offer a human callback."
    if not free:
        return f"FULL. No free slots at {ctr}, {c} on {d.isoformat()}. Offer another date or the other centre."
    return f"Free slots at {ctr}, {c} on {slots.pretty_date(d.isoformat())}: " + ", ".join(
        slots.pretty_time(t) for t in free
    )


async def prepare(state: CallState, record: dict) -> str:
    """Validate a booking and park it as pending. Returns the read-back script or an error."""
    key = booking_key(record)
    if key in state.confirmed:  # same request again: do not create a second booking
        return (
            f"ALREADY_BOOKED. This exact booking is already confirmed as {state.confirmed[key]}. "
            "Tell the customer it is already booked; do not book again."
        )
    if len(state.bookings) >= 3:
        return "LIMIT. This call already has 3 bookings. Offer a human agent for more."
    needs_slot = not str(record["time"]).startswith("callback")  # callbacks have no slot
    free: list[str] = []
    if needs_slot:
        try:
            free = await asyncio.wait_for(
                free_times(state, record["kind"], record["date"], record["location"]), SAVE_TIMEOUT_S
            )
        except Exception:  # noqa: BLE001
            return "SLOTS_UNAVAILABLE. The booking system is slow right now. Apologise and offer a human callback."
    if needs_slot and record["time"] not in free:
        return "SLOT_TAKEN. That time is not free. Call the availability tool and offer free times."
    state.pending = record
    state.pending_at_turn = state.user_turns
    return (
        "READ_BACK. It is NOT booked yet. In the customer's language, read back every detail "
        "below including the full mobile number, then ask 'Shall I book it?'. Call "
        "confirm_booking only after they say yes.\nDetails: " + record["readback"]
    )


async def _save_with_retry(state: CallState, rec: dict) -> None:
    last: Exception | None = None
    for attempt in range(2):
        try:
            await asyncio.wait_for(state.store.save_booking(rec), SAVE_TIMEOUT_S)
            return
        except Exception as e:  # noqa: BLE001
            if "slot taken" in str(e):
                raise
            last = e
            await asyncio.sleep(0.5)
    raise last  # type: ignore[misc]


@function_tool
async def confirm_booking(context: RunContext[CallState]) -> str:
    """Save the booking you just read back. Call ONLY after the customer clearly said yes."""
    s = context.userdata
    if not s.pending:
        return "NO_PENDING_BOOKING. Collect the details and call the prepare tool first."
    if s.user_turns <= s.pending_at_turn:
        return "NOT_CONFIRMED_YET. Read back the details and wait for the customer's yes."
    key = booking_key(s.pending)
    if key in s.confirmed:  # idempotent: a repeated confirm returns the same booking
        s.pending = None
        return f"BOOKED. Already confirmed as {s.confirmed[key]}. Do not book again."
    rec = dict(s.pending)
    rec.pop("readback", None)
    rec["call_id"] = s.call_id
    rec["booked_at"] = datetime.now(slots.IST).isoformat(timespec="seconds")
    try:
        await _save_with_retry(s, rec)
    except Exception as e:  # noqa: BLE001
        if "slot taken" in str(e):
            s.pending = None
            return "SLOT_TAKEN. Someone just took that slot. Apologise and offer other free times."
        s.save_failures += 1
        if s.save_failures == 1:  # keep the pending booking so a retry reuses the same id
            return (
                "SAVE_FAILED. Nothing was saved. Apologise briefly, say there is a short technical "
                "delay, and ask if you should try once more. If they say yes, call confirm_booking again."
            )
        try:
            await s.store.save_handoff(
                {"call_id": s.call_id, "reason": f"Booking {rec['booking_id']} could not be saved: "
                 f"{rec['kind']} {rec['date']} {rec['time']} {rec['location']}",
                 "priority": "normal", "name": rec["name"], "phone": rec["phone"]}
            )
            s.handoff_done = True
            logged = "A callback request was logged for this booking."
        except Exception:  # noqa: BLE001
            logged = "The callback request could not be logged either."
        s.pending = None
        return (
            f"SAVE_FAILED_TWICE. Nothing was booked. {logged} Apologise, tell the customer a human "
            "will call them back to complete the booking, and give 1800-102-1800 as a backup."
        )
    s.confirmed[key] = rec["booking_id"]
    s.bookings.append(rec["booking_id"])
    s.pending = None
    s.save_failures = 0
    spelled = " ".join(rec["booking_id"].replace("-", " "))
    return (
        f"BOOKED. Booking ID {rec['booking_id']} (say it as: {spelled}). Tell the customer it is "
        "confirmed, and mention once that this is a demo booking, not a real appointment."
    )


@function_tool
async def discard_pending_booking(context: RunContext[CallState]) -> str:
    """Drop the booking being read back, when the customer says no or wants to change details."""
    context.userdata.pending = None
    return "Discarded. Ask what they would like to change."
