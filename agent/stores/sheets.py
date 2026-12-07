"""Google Sheets store, through a small Apps Script web app (see docs/sheets_apps_script.js).

Why Apps Script instead of the Sheets API: no Google Cloud project, no
service-account JSON. The sheet owner pastes one script and gets one URL.
"""

from __future__ import annotations

import logging
import os

import httpx

log = logging.getLogger("maruti.sheets")


class SheetsStore:
    def __init__(self, url: str | None = None, secret: str | None = None):
        self.url = url or os.environ["SHEETS_WEBAPP_URL"]
        self.secret = secret or os.environ.get("SHEETS_SECRET", "")
        # Apps Script answers with a 302 redirect to the real response
        self.client = httpx.AsyncClient(timeout=10.0, follow_redirects=True)

    async def _post(self, action: str, record: dict) -> dict:
        from .base import latinise

        record = latinise(record)
        r = await self.client.post(
            self.url, json={"action": action, "secret": self.secret, "record": record}
        )
        r.raise_for_status()
        body = r.json()
        if not body.get("ok"):
            raise RuntimeError(f"sheet rejected {action}: {body}")
        return body

    async def taken_slots(self, kind: str, date: str, location: str) -> set[str]:
        r = await self.client.get(
            self.url, params={"action": "taken", "kind": kind, "date": date, "location": location, "secret": self.secret}
        )
        r.raise_for_status()
        return set(r.json().get("times", []))

    async def save_booking(self, record: dict) -> None:
        await self._post("booking", record)

    async def booking_status(self, record: dict) -> str:
        r = await self.client.get(
            self.url, params={"action": "status", "booking_id": record["booking_id"], "secret": self.secret}
        )
        r.raise_for_status()
        body = r.json()
        if body.get("ok") and "exists" in body:
            return "saved" if body["exists"] else "absent"
        # Older sheet script without the status action: a slot booking shows up as a taken time
        if not str(record.get("time", "")).startswith("callback"):
            taken = await self.taken_slots(record["kind"], record["date"], record.get("location", ""))
            return "saved" if record["time"] in taken else "absent"
        return "unknown"

    async def find_bookings(self, phone: str) -> list[dict]:
        r = await self.client.get(self.url, params={"action": "find", "phone": phone[-10:], "secret": self.secret})
        r.raise_for_status()
        body = r.json()
        if not body.get("ok"):  # e.g. an older sheet script without the "find" action
            raise RuntimeError(f"sheet rejected find: {body}")
        return list(body.get("bookings", []))

    async def cancel_booking(self, booking_id: str, phone: str, reason: str) -> None:
        await self._post("cancel", {"booking_id": booking_id, "phone": phone, "reason": reason})

    async def reschedule_booking(self, booking_id: str, phone: str, new_record: dict) -> None:
        await self._post("reschedule", {"booking_id": booking_id, "phone": phone, "new": new_record})

    async def update_booking(self, booking_id: str, phone: str, changes: dict) -> None:
        await self._post("update", {"booking_id": booking_id, "phone": phone, "changes": changes})

    async def save_handoff(self, record: dict) -> None:
        await self._post("handoff", record)

    async def save_transcript(self, record: dict) -> None:
        try:
            await self._post("transcript", record)
        except Exception:  # a logging failure must never break a call
            log.exception("could not save transcript")
