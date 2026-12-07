"""Shared booking flow: find centre -> check slots -> prepare -> read back -> yes -> confirm.

Enforced in code, not in the prompt:
- confirm_booking refuses unless a booking was prepared AND the caller spoke since the read-back.
- Idempotent: confirming (or re-requesting) the same booking twice returns the SAME booking id,
  never a second row. The id is generated once at prepare time and reused on every retry.
- The slot is re-checked right before saving, so a time taken a moment ago is never booked.
- A save that times out may still have gone through, so the store is asked for the booking's
  status before anything is sent again. A transaction is never blindly repeated.
- If the sheet is down: one safe retry, then the caller is told honestly; after a second failed
  confirm the callback request is logged for a human instead of looping.
- Every result carries a status (see results.py) and is also shown on the web page as a card.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time as _time
from datetime import date, datetime

from livekit.agents import RunContext, function_tool

from . import results as R
from . import slots
from .base import CallState

SAVE_TIMEOUT_S = 8.0


def booking_key(r: dict) -> str:
    time_part = "callback" if str(r["time"]).lower().startswith("callback") else r["time"]
    return "|".join(str(x) for x in (r["kind"], r["date"], time_part, r["location"], r["phone"]))


log = logging.getLogger("maruti.booking")
LOOKUP_TIMEOUT_S = 6.0   # one try at the bookings sheet; it is sometimes slow to wake up
CACHE_MAX_AGE_S = 600    # a recent answer for the same centre and date is good enough to offer times


async def free_times(state: CallState, kind: str, d: str, location: str) -> list[str]:
    """Free times from the bookings store. Tries twice; if the store is still slow, reuses this
    call's answer for the same centre and date from the last 10 minutes. The final save is
    re-checked by the store itself, so a slightly old list can never double-book a slot."""
    key = (kind, d, location)
    cache = state.__dict__.setdefault("slot_cache", {})
    last_err = None
    for attempt in range(2):
        try:
            taken = await asyncio.wait_for(state.store.taken_slots(kind, d, location), LOOKUP_TIMEOUT_S)
            free = [t for t in slots.times_for(date.fromisoformat(d)) if t not in taken]
            cache[key] = (_time.monotonic(), free)
            return free
        except Exception as e:  # noqa: BLE001
            last_err = e
            log.warning("slot lookup try %d failed for %s: %r", attempt + 1, key, e)
    hit = cache.get(key)
    if hit and _time.monotonic() - hit[0] < CACHE_MAX_AGE_S:
        log.warning("using this call's earlier slot list for %s", key)
        return list(hit[1])
    state.__dict__["last_store_error"] = type(last_err).__name__ if last_err else "unknown"
    raise last_err or RuntimeError("slot lookup failed")


def centre_said(state: CallState, ctr: str) -> bool:
    """True when the caller themselves named this centre (or spoke Devanagari, where the name is
    transliterated). With nothing recorded (direct tool calls in tests) it does not block."""
    if not state.said:
        return True
    heard = " ".join(state.said).lower()
    return ctr.lower() in heard or bool(re.search(r"[\u0900-\u097F]", heard))


def centre_named_by_caller(state: CallState, city: str) -> str | None:
    """The centre of this city the caller named most recently, if exactly one in that message."""
    for text in reversed(state.said):
        low = text.lower()
        hits = [c for c in slots.CENTRES[city] if c.lower() in low]
        if hits:
            return hits[0] if len(hits) == 1 else None
    return None


NEAREST = re.compile(r"near(est|er|by)?\b|close(r|st)?\b|जवळ|नज़दीक|नजदीक|पास (वाला|वाली|का|की)|\bpaas\b|najdik", re.I)


async def centre_gate(state: CallState, city: str, centre: str, noun: str = "centre") -> tuple[str | None, str | None]:
    """(centre, None) when the caller chose a valid centre; else (None, result text).
    Riya never picks a centre for the caller: she offers the list and the caller chooses."""
    options = slots.CENTRES[city]
    ctr = slots.norm_centre(city, slots.clean(centre))
    if ctr and centre_said(state, ctr):
        return ctr, None
    named = centre_named_by_caller(state, city)  # the model left it blank, but the caller said it
    if named:
        return named, None
    await R.emit(state, {"card": "centres", "status": R.SUCCESS, "source": R.SRC_CENTRES,
                         "title": f"Centres in {city}", "items": list(options)})
    said_near = bool(state.said) and bool(NEAREST.search(state.said[-1]))
    extra = (" The caller asked for the nearest one, but you do not know where they live: NEVER say a " + noun + " is nearer "
             "or closer. Ask which area or landmark they are in, or let them pick from the list.") if said_near else ""
    return None, R.text("NEED_CENTRE", R.VALIDATION_FAILURE,
                        f"The caller has not chosen a {noun} yet. {city} has: {', '.join(options)}. Offer these and let "
                        "the caller pick; never choose one for them and never say 'I think you mean'." + extra)


@function_tool
async def find_centres(context: RunContext[CallState], city: str) -> str:
    """List the demo centres available in a city (test drive showrooms and service workshops).

    Args:
        city: one of the bookable cities listed in your instructions
    """
    s = context.userdata
    c = slots.norm_city(city)
    if not c:
        return R.text("INVALID_CITY", R.VALIDATION_FAILURE, f"Available cities: {', '.join(slots.CITIES)}.")
    await R.emit(s, {"card": "centres", "status": R.SUCCESS, "source": R.SRC_CENTRES,
                     "title": f"Centres in {c}", "items": list(slots.CENTRES[c])})
    named = centre_named_by_caller(s, c)
    hint = (f" The caller already chose {named}: do NOT ask which centre again, continue the booking with {named}."
            if named else "")
    return R.text("CENTRES", R.SUCCESS, f"Demo centres in {c}: " + ", ".join(slots.CENTRES[c]) + "." + hint)


async def check_availability(state: CallState, kind: str, city: str, date_iso: str, centre: str,
                             wanted: str = "") -> str:
    c = slots.norm_city(city)
    if not c:
        return R.text("INVALID_CITY", R.VALIDATION_FAILURE, f"Available cities: {', '.join(slots.CITIES)}.")
    ctr, need = await centre_gate(state, c, centre, "workshop" if kind == "service" else "centre")
    if need:
        return need
    d = slots.norm_date(date_iso)
    said_last = state.said[-1] if state.said else ""
    asked = slots.date_from_words(said_last)
    note = ""
    if asked and asked in slots.bookable_dates() and asked != d:
        # the caller named a day ("Saturday", "tomorrow", "this weekend"); India time decides which date that is
        d = asked
        note = f" The caller asked for {slots.pretty_date(d.isoformat())}, so these are that day's times."
    if not d:
        days = ", ".join(f"{x.isoformat()} ({x.strftime('%a')})" for x in slots.bookable_dates())
        return R.text("INVALID_DATE", R.VALIDATION_FAILURE, f"Bookable dates (India time, Sundays included): {days}.")
    await R.working(state, "Checking available times")
    title = f"{ctr}, {c} - {slots.pretty_date(d.isoformat())}"
    try:
        free = await asyncio.wait_for(
            free_times(state, kind, d.isoformat(), slots.location_key(c, ctr)), 2 * LOOKUP_TIMEOUT_S + 1
        )
    except Exception:  # noqa: BLE001
        await R.emit(state, {"card": "slots", "status": R.SERVICE_UNAVAILABLE, "source": R.SRC_AVAILABILITY,
                             "title": title, "items": []})
        return R.text("SLOTS_UNAVAILABLE", R.SERVICE_UNAVAILABLE,
                      "The booking system did not answer after two tries. Nothing is booked. Apologise once, "
                      "and offer to try again in a moment or to arrange a human callback.")
    await R.emit(state, {"card": "slots", "status": R.SUCCESS if free else R.NO_RESULTS,
                         "source": R.SRC_AVAILABILITY, "title": title,
                         "items": [slots.pretty_time(t) for t in free]})
    if not free:
        return R.text("FULL", R.NO_RESULTS, f"No free slots at {ctr}, {c} on {d.isoformat()}. Offer another date or the other centre.")
    w = slots.norm_time(wanted) if wanted else None
    if w and w in free:
        state.prepare_next = {"test_drive": "prepare_test_drive", "service": "prepare_service_booking"}.get(kind, "")
        return R.text("SLOTS", R.SUCCESS, f"The requested time {slots.pretty_time(w)} is FREE at {ctr}, {c} on "
                      f"{slots.pretty_date(d.isoformat())}. If you have every other detail, call the prepare tool "
                      "NOW with this time; do not offer other times or ask 'Shall I book it?' yourself." + note)
    if w:
        near = sorted(free, key=lambda t: abs(int(t[:2]) * 60 + int(t[3:]) - int(w[:2]) * 60 - int(w[3:])))[:3]
        return R.text("SLOTS", R.SUCCESS, f"The requested time {slots.pretty_time(w)} is NOT free at {ctr}, {c} on "
                      f"{slots.pretty_date(d.isoformat())}. Nearest free times: "
                      + ", ".join(slots.pretty_time(t) for t in sorted(near)) + ". Offer these." + note)
    part = slots.part_of_day(said_last) or next((p for p in (slots.part_of_day(x) for x in reversed(state.said[-3:])) if p), None)
    offer = slots.in_part(free, part)
    label = ""
    if part and offer:
        label = f" {part}"
    elif part:
        offer = free
        note += f" There are no free {part} times that day; say so and offer these other times."
    return R.text("SLOTS", R.SUCCESS, f"Free{label} slots at {ctr}, {c} on {slots.pretty_date(d.isoformat())}: " + ", ".join(
        slots.pretty_time(t) for t in offer
    ) + f". Earliest{label}: {slots.pretty_time(offer[0])}. Offer only these times, at most 3 aloud; "
        "if the customer wants the earliest or any slot, offer just the earliest. If the customer "
        "already chose one of these times and gave every other detail, call the prepare tool NOW "
        "in this turn; do not ask 'Shall I book it?' yourself." + note)


async def prepare(state: CallState, record: dict) -> str:
    """Validate a booking and park it as pending. Returns the read-back script or an error."""
    if state.phone_invalid_pending:
        return R.text("INVALID", R.VALIDATION_FAILURE,
                      "The number the caller last said is not a valid 10-digit mobile number (it must start with 6-9). "
                      "Tell them so plainly and ask them to say the number again. Never reuse an earlier number.")
    key = booking_key(record)
    if key in state.confirmed:  # same request again: do not create a second booking
        return R.text("ALREADY_BOOKED", R.SUCCESS,
                      f"This exact booking is already confirmed as {state.confirmed[key]}. "
                      "Tell the customer it is already booked; do not book again.")
    if len(state.bookings) >= 3:
        return R.text("LIMIT", R.VALIDATION_FAILURE, "This call already has 3 bookings. Offer a human agent for more.")
    needs_slot = not str(record["time"]).lower().startswith("callback")  # callbacks have no slot
    if needs_slot:
        await R.working(state, "Checking that time is free")
        try:
            free = await asyncio.wait_for(
                free_times(state, record["kind"], record["date"], record["location"]), 2 * LOOKUP_TIMEOUT_S + 1
            )
        except Exception:  # noqa: BLE001
            return R.text("SLOTS_UNAVAILABLE", R.SERVICE_UNAVAILABLE,
                          "Could not reach the booking system. Nothing is booked. Apologise and offer a human callback.")
        if record["time"] not in free:
            offer = ", ".join(slots.pretty_time(t) for t in free) or "none on this date"
            return R.text("SLOT_TAKEN", R.SLOT_UNAVAILABLE, f"That time is not free. Free times: {offer}.")
    # Read-back hygiene: once a number was confirmed in an earlier booking, don't read it again.
    if state.bookings and state.customer_phone == record["phone"]:
        import re as _re

        record["readback"] = _re.sub(r",? mobile [0-9 ,]+", "", record["readback"])
    state.pending = record
    state.pending_at_turn = state.user_turns
    state.customer_name, state.customer_phone = record["name"], record["phone"]
    state.customer_car = record.get("car_model", "").split(" (")[0] or state.customer_car
    state.customer_city = record.get("location", "").split(" - ")[0] or state.customer_city
    await R.emit(state, {"card": "summary", "status": "awaiting_confirmation", "source": "Please check these details",
                         "title": record.get("title", "Booking"), "fields": record.get("fields", [])})
    state.brief = record["readback"] + " Shall I book it?"  # spoken as-is if the model's read-back is blocked
    return R.text(
        "READ_BACK", R.SUCCESS,
        "It is NOT booked yet. In the customer's language, read back the details below in ONE short "
        "sentence that keeps every detail listed, including the showroom name if listed (say a mobile number, if listed, in two groups of five digits), then ask "
        "'Shall I book it?'. Call confirm_booking only after they say yes.\nDetails: " + record["readback"],
    )


class SlotTaken(Exception):
    pass


async def _save_with_retry(state: CallState, rec: dict) -> None:
    """Save once; on failure ask the store whether it went through before sending it again."""
    last: Exception | None = None
    for attempt in range(2):
        try:
            await asyncio.wait_for(state.store.save_booking(rec), SAVE_TIMEOUT_S)
            return
        except Exception as e:  # noqa: BLE001
            if "slot taken" in str(e):
                raise SlotTaken() from e
            last = e
        # The result is unknown (a timeout can still have written the row): check first.
        try:
            status = await asyncio.wait_for(state.store.booking_status(rec), SAVE_TIMEOUT_S)
        except Exception:  # noqa: BLE001
            status = "unknown"
        if status == "saved":
            return
        if status == "unknown":
            break  # never resend blindly; the caller is told it is not confirmed
        await asyncio.sleep(0.5)
    raise last  # type: ignore[misc]


@function_tool
async def confirm_booking(context: RunContext[CallState]) -> str:
    """Save the booking you just read back. Call ONLY after the customer clearly said yes."""
    s = context.userdata
    if not s.pending:
        return R.text("NO_PENDING_BOOKING", R.VALIDATION_FAILURE, "Collect the details and call the prepare tool first.")
    if s.user_turns <= s.pending_at_turn:
        return R.text("NOT_CONFIRMED_YET", R.VALIDATION_FAILURE, "Read back the details and wait for the customer's yes.")
    key = booking_key(s.pending)
    if key in s.confirmed:  # idempotent: a repeated confirm returns the same booking
        s.pending = None
        return R.text("BOOKED", R.SUCCESS, f"Already confirmed as {s.confirmed[key]}. Do not book again.")
    rec = dict(s.pending)
    title, fields = rec.pop("title", "Booking"), rec.pop("fields", [])
    what = rec.pop("readback", "") or title
    rec["call_id"] = s.call_id
    rec["booked_at"] = datetime.now(slots.IST).isoformat(timespec="seconds")
    await R.working(s, "Booking")
    # Re-check the slot right before saving: it may have been taken since the read-back.
    if not str(rec["time"]).lower().startswith("callback"):
        try:
            free = await asyncio.wait_for(free_times(s, rec["kind"], rec["date"], rec["location"]), 2 * LOOKUP_TIMEOUT_S + 1)
        except Exception:  # noqa: BLE001
            free = None  # unknown: the store's own double-booking guard still protects the save
        if free is not None and rec["time"] not in free:
            s.pending = None
            offer = ", ".join(slots.pretty_time(t) for t in free) or "none on this date"
            await R.emit(s, {"card": "result", "status": R.SLOT_UNAVAILABLE, "source": R.SRC_AVAILABILITY,
                             "title": "That time was just taken", "fields": fields})
            return R.text("SLOT_TAKEN", R.SLOT_UNAVAILABLE,
                          f"Someone just took that slot. Nothing was booked. Free times now: {offer}.")
    try:
        await _save_with_retry(s, rec)
    except SlotTaken:
        s.pending = None
        await R.emit(s, {"card": "result", "status": R.SLOT_UNAVAILABLE, "source": R.SRC_AVAILABILITY,
                         "title": "That time was just taken", "fields": fields})
        return R.text("SLOT_TAKEN", R.SLOT_UNAVAILABLE, "Someone just took that slot. Nothing was booked. Offer other free times.")
    except Exception:  # noqa: BLE001
        s.save_failures += 1
        await R.emit(s, {"card": "result", "status": R.SERVICE_UNAVAILABLE, "source": "Booking system",
                         "title": "Not booked - the booking system did not respond", "fields": fields})
        if s.save_failures == 1:  # keep the pending booking so a retry reuses the same id
            return R.text(
                "SAVE_FAILED", R.SERVICE_UNAVAILABLE,
                "Nothing was saved. Apologise briefly, say there is a short technical "
                "delay, and ask if you should try once more. If they say yes, call confirm_booking again.",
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
        return R.text(
            "SAVE_FAILED_TWICE", R.SERVICE_UNAVAILABLE,
            f"Nothing was booked. {logged} Apologise, tell the customer a human "
            "will call them back to complete the booking, and give 1800-102-1800 as a backup.",
        )
    s.confirmed[key] = rec["booking_id"]
    s.bookings.append(rec["booking_id"])
    s.pending = None
    s.save_failures = 0
    phone = rec.get("phone", "")
    sms = (f"Maruti Suzuki: your {title.lower()} is confirmed. Ref {rec['booking_id']}. "
           + "; ".join(f"{k}: {v}" for k, v in fields if k not in ("Name", "Mobile")) + ".")
    await R.emit(s, {"card": "confirmation", "status": R.SUCCESS, "source": R.SRC_BOOKING,
                     "title": title + " confirmed", "reference": rec["booking_id"], "fields": fields,
                     "sms": {"to": f"xxxxxx{phone[-4:]}" if phone else "", "text": sms}})
    return R.text(
        "BOOKED", R.SUCCESS,
        f"Booking ID {rec['booking_id']}. What was booked: {what} State only THIS booking, nothing else. "
        "Reply in this order, short: (1) it is confirmed and the details are sent to their mobile by SMS and shown on screen; "
        "(2) you MUST thank them (Thank you / धन्यवाद / धन्यवाद) - never skip the thanks; (3) offer once: 'I can read out the booking "
        "reference if you would like.' Do not read the reference out unprompted; if they say yes, read it slowly. "
        "(Demo: the SMS is simulated and shown on screen; say 'demo booking' once per call.) "
        f"SMS text (simulated, logged): {sms}",
    )


@function_tool
async def discard_pending_booking(context: RunContext[CallState]) -> str:
    """Drop the booking or booking change being read back, when the customer says no or wants to change something."""
    context.userdata.pending = None
    context.userdata.pending_change = None
    await R.emit(context.userdata, {"card": "clear"})
    return R.text("DISCARDED", R.SUCCESS, "Nothing was booked. Ask what they would like to change.")
