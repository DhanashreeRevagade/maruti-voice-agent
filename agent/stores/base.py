"""The storage contract. Any database just has to implement these 5 methods.

To move from Google Sheets to Postgres/Supabase/Firestore: write one new
class with these methods, register it in get_store(), and change
[store] backend in config.toml.
"""

from __future__ import annotations

import logging
import os
from typing import Protocol


class Store(Protocol):
    async def taken_slots(self, kind: str, date: str, location: str) -> set[str]:
        """Times already booked for kind ('test_drive' | 'service') at location on date (YYYY-MM-DD)."""

    async def save_booking(self, record: dict) -> None:
        """Persist a confirmed booking. record includes booking_id, kind, date, time..."""

    async def booking_status(self, record: dict) -> str:
        """'saved', 'absent' or 'unknown' for record['booking_id']. Used after a timeout, so a
        booking that may already have gone through is checked before it is ever sent again."""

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
