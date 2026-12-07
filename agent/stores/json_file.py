"""Local JSON file store. Used for development and the automated tests."""

from __future__ import annotations

import asyncio
import json
import os
from datetime import datetime
from pathlib import Path

from .base import is_active


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class JsonFileStore:
    def __init__(self, path: str | None = None):
        self.path = Path(path or os.environ.get("JSON_STORE_PATH", "data/store.json"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = asyncio.Lock()

    def _load(self) -> dict:
        if self.path.exists():
            return json.loads(self.path.read_text())
        return {"bookings": [], "handoffs": [], "transcripts": []}

    def _save(self, data: dict) -> None:
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=1))

    async def taken_slots(self, kind: str, date: str, location: str) -> set[str]:
        data = self._load()
        return {b["time"] for b in data["bookings"] if b["kind"] == kind and b["date"] == date
                and b.get("location") == location and is_active(b.get("status"))}

    async def _append(self, key: str, record: dict) -> None:
        from .base import latinise

        record = latinise(record)
        async with self._lock:
            data = self._load()
            data[key].append(record)
            self._save(data)

    async def save_booking(self, record: dict) -> None:
        await self._append("bookings", {"status": "Booked", **record})

    async def booking_status(self, record: dict) -> str:
        ids = {b.get("booking_id") for b in self._load()["bookings"]}
        return "saved" if record["booking_id"] in ids else "absent"

    async def find_bookings(self, phone: str) -> list[dict]:
        return [b for b in self._load()["bookings"]
                if str(b.get("phone", ""))[-10:] == phone[-10:] and is_active(b.get("status"))]

    def _owned(self, data: dict, booking_id: str, phone: str) -> dict:
        for b in data["bookings"]:
            if b.get("booking_id") == booking_id:
                if str(b.get("phone", ""))[-10:] != phone[-10:]:
                    raise RuntimeError("not your booking")
                if not is_active(b.get("status")):
                    raise RuntimeError("booking not active")
                return b
        raise RuntimeError("booking not found")

    async def cancel_booking(self, booking_id: str, phone: str, reason: str) -> None:
        async with self._lock:
            data = self._load()
            b = self._owned(data, booking_id, phone)
            b.update(status="Cancelled", updated_at=_now(), change_note=reason)
            self._save(data)

    async def reschedule_booking(self, booking_id: str, phone: str, new_record: dict) -> None:
        async with self._lock:
            data = self._load()
            b = self._owned(data, booking_id, phone)
            r = new_record
            if any(x["kind"] == r["kind"] and x["date"] == r["date"] and x["time"] == r["time"]
                   and x.get("location") == r.get("location") and is_active(x.get("status"))
                   and x is not b for x in data["bookings"]):
                raise RuntimeError("slot taken")
            b.update(status=f"Rescheduled to {r['booking_id']}", updated_at=_now())
            data["bookings"].append({"status": f"Booked (rescheduled from {booking_id})", **r})
            self._save(data)

    async def update_booking(self, booking_id: str, phone: str, changes: dict) -> None:
        async with self._lock:
            data = self._load()
            b = self._owned(data, booking_id, phone)
            b.update({k: v for k, v in changes.items() if k in ("car_model", "details")})
            b.update(status="Updated", updated_at=_now())
            self._save(data)

    async def save_handoff(self, record: dict) -> None:
        await self._append("handoffs", record)

    async def save_transcript(self, record: dict) -> None:
        await self._append("transcripts", record)
