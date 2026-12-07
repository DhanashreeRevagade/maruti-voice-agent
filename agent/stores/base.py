"""The storage contract. Any database just has to implement these methods.

To move from Google Sheets to Postgres/Supabase/Firestore: write one new
class with these methods, register it in get_store(), and change
[store] backend in config.toml.
"""

from __future__ import annotations

import logging
import os
from typing import Protocol


INACTIVE = ("cancelled", "rescheduled")  # statuses whose slot is free again


def is_active(status: str | None) -> bool:
    return not str(status or "").lower().startswith(INACTIVE)


class Store(Protocol):
    async def taken_slots(self, kind: str, date: str, location: str) -> set[str]:
        """Times already booked for kind ('test_drive' | 'service') at location on date (YYYY-MM-DD)."""

    async def save_booking(self, record: dict) -> None:
        """Persist a confirmed booking. record includes booking_id, kind, date, time..."""

    async def booking_status(self, record: dict) -> str:
        """'saved', 'absent' or 'unknown' for record['booking_id']. Used after a timeout, so a
        booking that may already have gone through is checked before it is ever sent again."""

    async def find_bookings(self, phone: str) -> list[dict]:
        """Active bookings (not cancelled or rescheduled) made with this 10-digit mobile number."""

    async def cancel_booking(self, booking_id: str, phone: str, reason: str) -> None:
        """Mark a booking Cancelled (the row is kept, never deleted). The phone must match."""

    async def reschedule_booking(self, booking_id: str, phone: str, new_record: dict) -> None:
        """Mark the old booking 'Rescheduled' and save new_record (a new booking id) in its place,
        in one step. Raises an error containing 'slot taken' if the new time is not free."""

    async def update_booking(self, booking_id: str, phone: str, changes: dict) -> None:
        """Change details in place (car_model, details). Status becomes 'Updated'."""

    async def save_handoff(self, record: dict) -> None:
        """Persist a request for a human agent to call the customer back."""

    async def save_transcript(self, record: dict) -> None:
        """Persist one finished call: id, started, ended, models used, full transcript JSON."""


def get_store(backend: str) -> Store:
    if backend == "sheets" and not os.environ.get("SHEETS_WEBAPP_URL"):
        logging.getLogger("maruti.store").warning(
            "SHEETS_WEBAPP_URL not set: falling back to the local JSON store (data is lost on redeploy)"
        )
        backend = "json"
    if backend == "sheets":
        from .sheets import SheetsStore

        return SheetsStore()
    if backend == "json":
        from .json_file import JsonFileStore

        return JsonFileStore()
    raise ValueError(f"Unknown store backend '{backend}'")


def latinise(record: dict) -> dict:
    """English letters for everything stored (names, addresses, notes): Devanagari is transliterated by
    rule so the database can be searched and matched whatever language the caller spoke. The verbatim
    words remain in the call transcript. Transcript turns are left alone."""
    from ..translit import latin

    return {k: (v if k == "turns" else latin(v) if isinstance(v, str) else v) for k, v in record.items()}
