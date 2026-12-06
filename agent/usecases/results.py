"""One result contract for every tool, shared by the agent and the web page.

Each tool answers the model with text that starts with a CODE and a status, for example
"FULL (status: no_results). No free slots ...". The status is one of six fixed values, and
the core prompt says how to respond to each, so a technical failure can never be spoken as
a success. The same result is pushed to the web page as a card, so the page shows only what
a tool actually returned (centres, slots, the summary awaiting "yes", the confirmation with
the reference from the store). The page never makes up options of its own.
"""

from __future__ import annotations

import logging
from datetime import datetime

from .slots import IST

SUCCESS = "success"
NO_RESULTS = "no_results"
VALIDATION_FAILURE = "validation_failure"
SLOT_UNAVAILABLE = "slot_unavailable"
SERVICE_UNAVAILABLE = "service_unavailable"
ERROR = "error"
STATUSES = (SUCCESS, NO_RESULTS, VALIDATION_FAILURE, SLOT_UNAVAILABLE, SERVICE_UNAVAILABLE, ERROR)

# Where a card's content came from, shown as a small tag on the page.
SRC_AVAILABILITY = "Retrieved from the availability system (demo data)"
SRC_CENTRES = "Demo centre list (simulated)"
SRC_BOOKING = "Confirmed by the booking system (demo)"
SRC_FAQ = "Verified FAQ"
SRC_GUIDE = "Approved self-check guide"

PROMPT_RULES = """
Tool results start with a CODE and a status. Respond by status, never by guessing:
- success: use only what the result says. Never add a centre, time, ID or fact it did not return.
- no_results: say nothing was found and offer another date, centre or city.
- validation_failure: ask the customer only for the detail that needs fixing.
- slot_unavailable: say that time was just taken, offer only the free times in the result.
- service_unavailable or error: say you could not get it right now and that nothing was booked.
  Never say a booking went through unless the result code is BOOKED.
"""

log = logging.getLogger("maruti.results")


def now_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


def text(code: str, status: str, message: str) -> str:
    assert status in STATUSES, status
    return f"{code} (status: {status}). {message}"


async def emit(state, card: dict) -> None:
    """Push a card to the web page. Silently skipped in text evals and tests."""
    state.cards_turn = getattr(state, "user_turns", -1)
    if not getattr(state, "notify", None):
        return
    try:
        await state.notify({"type": "card", "checked_at": now_iso(), **card})
    except Exception:  # noqa: BLE001
        log.debug("card send failed", exc_info=True)


async def working(state, label: str) -> None:
    """Tell the page what is being done right now, e.g. 'Checking available times'."""
    if getattr(state, "notify", None):
        try:
            await state.notify({"type": "working", "label": label})
        except Exception:  # noqa: BLE001
            pass
