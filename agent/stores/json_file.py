"""Local JSON file store. Used for development and the automated tests."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path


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
        return {b["time"] for b in data["bookings"] if b["kind"] == kind and b["date"] == date and b.get("location") == location}

    async def _append(self, key: str, record: dict) -> None:
        async with self._lock:
            data = self._load()
            data[key].append(record)
            self._save(data)

    async def save_booking(self, record: dict) -> None:
        await self._append("bookings", record)

    async def booking_status(self, record: dict) -> str:
        ids = {b.get("booking_id") for b in self._load()["bookings"]}
        return "saved" if record["booking_id"] in ids else "absent"

    async def save_handoff(self, record: dict) -> None:
        await self._append("handoffs", record)

    async def save_transcript(self, record: dict) -> None:
        await self._append("transcripts", record)
