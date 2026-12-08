"""What every use case module provides, and the per-call state they share.

To add a use case (say "insurance renewal"): create usecases/insurance.py with
NAME, INSTRUCTIONS (2-4 lines) and TOOLS, then add "insurance" to
[usecases] enabled in config.toml.
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from typing import Any

from ..knowledge.base import KnowledgeBase
from ..stores.base import Store


@dataclass
class CallState:
    """Everything the tools may know about the current call.

    Identity comes from the session (call_id), never from what the model says.
    """

    call_id: str
    store: Store
    kb: KnowledgeBase
    user_turns: int = 0  # incremented by the session on every final user transcript
    pending: dict[str, Any] | None = None  # booking awaiting the customer's "yes"
    pending_at_turn: int = -1
    bookings: list[str] = field(default_factory=list)
    handoff_done: bool = False
    confirmed: dict[str, str] = field(default_factory=dict)  # idempotency: booking key -> booking id
    save_failures: int = 0
    forced_at_turn: int = -1  # guards: at most one forced tool call per user turn
    ts_forced: set = field(default_factory=set)
    last_user_text: str = ""
    said: list = field(default_factory=list)  # everything the caller said, in order (centre and phone checks)
    noted_turn: int = -1
    prepare_next: str = ""  # the caller's chosen time is free: the next model step must be the prepare tool
    phone_invalid_pending: bool = False  # the caller's latest number was not a valid mobile number
    handoff_wait: bool = False  # a callback was asked for but no number yet: wait for it
    safety_turn: int = -99  # user turn when a safety answer was last forced (it re-arms after 3 turns)
    fallback_streak: int = 0  # consecutive replies that were the 'no verified information' line
    emergency: bool = False  # an emergency was reported: no "anything else?" afterwards
    last_model: str = ""  # the model the caller is talking about, for "its variants" follow-ups
    brief: str = ""  # short spoken summary of the last model facts retrieved
    cards_turn: int = -1  # user turn in which a result card was last shown on the page
    recent_agent_text: str = ""  # for the echo guard
    speaking_text: str = ""  # the reply Riya is speaking right now (echo guard)
    heard_as: dict = field(default_factory=dict)  # caller text -> what the model reads (invented car names)
    agent_speaking: bool = False
    agent_stopped_at: float = 0.0
    reply_lang: str = "hi"  # sticky reply language, see language.py
    english_streak: int = 0
    lang_locked: bool = False  # the caller's language was seen once: later switches need a clear signal
    lang_pending: str = ""  # a different language seen once; a second message confirms the switch
    set_tts_language: Any = None  # callable(lang) set by the session
    customer_name: str = ""  # remembered after the first valid booking details in this call
    customer_phone: str = ""
    customer_car: str = ""
    customer_city: str = ""
    notify: Any = None  # async callable(dict): pushes a status message to the web page
    # changing or cancelling existing bookings (manage_booking.py)
    lookup_phones: set = field(default_factory=set)
    found_bookings: list = field(default_factory=list)
    pending_change: dict | None = None
    pending_change_at_turn: int = -1
    changes_done: int = 0
    # graceful ending (wrap_up.py)
    resolved: str = ""  # caller's answer to "was your issue resolved?": yes | no | partly | not_answered
    end_requested_at: float = 0.0
    ended_by: str = ""  # agent (after wrap-up) | caller | time_limit
    on_guard: Any = None  # callable(dict): records a blocked sentence in the call transcript


@dataclass
class UseCase:
    name: str
    instructions: str
    tools: list


def load_usecases(names: list[str]) -> list[UseCase]:
    out = []
    for n in names:
        mod = importlib.import_module(f".{n}", package=__package__)
        out.append(UseCase(mod.NAME, mod.INSTRUCTIONS.strip(), list(mod.TOOLS)))
    return out
