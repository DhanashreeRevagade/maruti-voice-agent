"""English copy of a call transcript, for searching and reporting.

Every spoken turn keeps its verbatim words in "text". Turns that are not already plain English get an
extra "text_en" (translated in one batch when the call ends). If the translation fails, the
transcript is saved without it; nothing is lost and the call is never blocked.
"""

from __future__ import annotations

import json
import logging
import re

log = logging.getLogger("maruti.transcript")
TEXT_ROLES = ("user", "assistant", "guard")
MAX_TURNS = 120  # a 15-minute call is far below this


def needs_english(text: str) -> bool:
    """True when the text has letters outside plain English (Devanagari, Kannada, ...)."""
    return bool(re.search(r"[^\x00-\x7F‘-‟–—₹]", text or "")) and bool(re.search(r"[^\x00-\x7F]", text))


async def add_english(turns: list[dict], translate) -> int:
    """translate(list[str]) -> list[str] (same length). Adds "text_en" in place; returns how many were added."""
    idx = [i for i, t in enumerate(turns) if t.get("role") in TEXT_ROLES and isinstance(t.get("text"), str)
           and needs_english(t["text"])][:MAX_TURNS]
    if not idx:
        return 0
    try:
        out = await translate([turns[i]["text"] for i in idx])
    except Exception:  # noqa: BLE001
        log.warning("transcript translation failed; saving without text_en", exc_info=True)
        return 0
    if not isinstance(out, list) or len(out) != len(idx):
        log.warning("transcript translation returned %r items for %d turns", len(out) if isinstance(out, list) else out, len(idx))
        return 0
    n = 0
    for i, en in zip(idx, out):
        if isinstance(en, str) and en.strip():
            turns[i]["text_en"] = en.strip()
            n += 1
    return n


PROMPT = ("Translate each string in the JSON array to plain English, keeping names, car models, numbers and places. "
          "Return ONLY a JSON array of strings with exactly the same number of items in the same order.")


def parse_array(raw: str) -> list:
    m = re.search(r"\[.*\]", raw, re.S)
    return json.loads(m.group(0)) if m else []
