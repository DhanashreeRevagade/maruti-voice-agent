"""Deterministic guards that decide, in code, when the model MUST call a specific tool.

Why: in testing, Sarvam 105B sometimes narrates ("let me check", "your booking is done") instead
of calling the tool. For the few moments where a missed call is costly (a safety complaint, a
caller saying yes to a read-back, a stuck car, a known troubleshooting topic), code forces the
tool call for that turn. Everything else stays free-form.
"""

from __future__ import annotations

import re

from .usecases.base import CallState
from .usecases.troubleshooting import is_safety_issue, is_urgent_breakdown

AFFIRM = re.compile(
    r"^\W*(yes|yeah|yep|yup|sure|ok|okay|correct|right|confirm|confirmed|go ahead|book it|that'?s (right|correct)|"
    r"haan|han|haa|ha|ji|ji haan|theek hai|thik hai|sahi hai|sahi|kar do|book kar do|bilkul|हाँ|हां|जी|ठीक है|सही है|कर दो|बुक कर दो)(?![A-Za-z0-9_])",
    re.I,
)
CHANGE_WORDS = re.compile(
    r"\b(no|nahi|nahin|not|wait|but|instead|change|actually|sorry|lekin|par|rukk?o|cancel|wrong|galat)\b|नहीं|रुको|लेकिन|बदल|गलत",
    re.I,
)

TOPICS = {
    "wont_start": re.compile(r"(won'?t|not|can'?t|doesn'?t) start|start nahi|स्टार्ट नहीं|clicking sound|dead battery", re.I),
    "ac_not_cooling": re.compile(r"\bac\b|a/c|air ?con|cooling|thanda|एसी|ठंडा", re.I),
    # a mileage COMPLAINT, not mileage as a buying priority ("budget and mileage matter")
    "low_mileage": re.compile(
        r"(mileage|average|माइलेज|मायलेज|fuel efficiency).{0,30}(kam|low|less|drop|poor|bad|reduced|gir|कम|घट|गिर)|"
        r"(low|poor|bad|less|kam|कम|खराब)\s*(mileage|average|माइलेज|मायलेज|fuel efficiency)", re.I),
    "bluetooth_infotainment": re.compile(r"bluetooth|infotainment|touchscreen|ब्लूटूथ|carplay|android auto", re.I),
    "overheating": re.compile(r"overheat|temperature (is )?high|engine (is )?hot|ओवरहीट|इंजन गर्म", re.I),
}


# The caller asks for a person: hand off at once (the model sometimes asks for details first)
HUMAN_REQUEST = re.compile(
    r"(talk|speak|connect|transfer|put me through|baat|बात|connect kar)\w*\b.{0,25}"
    r"(human|real person|a person|someone|agent|representative|executive|insaan|इंसान|व्यक्ति|एजेंट)"
    r"|(human|real person|insaan|इंसान|एजेंट)\b.{0,20}(se baat|से बात|chahiye|चाहिए|please|now|abhi|अभी)",
    re.I,
)

# Product fact questions: the knowledge base must be searched before any answer
PRODUCT_Q = re.compile(
    r"diesel|petrol|\bcng\b|hybrid|electric|\bev\b|mileage|average|variant|feature|airbag|ncap|safety|safe\b|"
    r"sunroof|automatic|\bamt\b|engine|warranty|price|kimat|keemat|best|better|compare|difference|"
    r"\badas\b|\babs\b|\besp\b|bncap|clearance|seater|\bsuvs?\b|budget|\bmodels\b|मॉडल्स|मॉडेल्स|"
    r"colou?rs?|\bcars\b|गाड्या|गाड़ियाँ|\bboot\b|\bnexa\b|\barena\b|seating|touchscreen|infotainment|\bscreen\b|dimension|रंग|कलर|बूट|"
    r"डीज़ल|डीजल|डिझेल|पेट्रोल|सीएनजी|माइलेज|मायलेज|वेरिएंट|फीचर|एयरबैग|सेफ्टी|सुरक्षित|कीमत|किंमत|दाम|वारंटी|इंजन|इंजिन|तुलना|बनाम|बारे में|बद्दल|जानकारी|माहिती",
    re.I,
)

# "service book karni hai" with a fault: the caller asked to BOOK, so tips must not be forced first
# (a showroom visit, callback, test drive, loan or exchange request is a booking too: "I want to buy a
# new Grand Vitara hybrid, visit the showroom on Monday" must not be answered from the FAQ first)
BOOK_INTENT = re.compile(
    r"\bbook|booking|appointment|बुक|अपॉइंटमेंट|\bvisit|showroom|call ?back|test.?drive|\bloan\b|exchange|"
    r"शोरूम|विज़िट|विजिट|लोन|एक्सचेंज|ड्राइव|बुकिंग", re.I)


def is_affirmation(text: str, allow_cancel: bool = False) -> bool:
    """A short yes. For a cancellation read-back, "yes, cancel it" is a yes too."""
    t = text.strip()
    check = re.sub(r"\bcancel\b|कैंसल", "", t, flags=re.I) if allow_cancel else t
    return bool(t) and len(t.split()) <= 6 and bool(AFFIRM.search(t)) and not CHANGE_WORDS.search(check)


def troubleshooting_topic(text: str) -> str | None:
    return next((k for k, rx in TOPICS.items() if rx.search(text)), None)


COMPARE_Q = re.compile(r"compar|फरक|\bvs\.?\b|versus|difference between|बनाम|तुलना|फर्क|अंतर|तुलना", re.I)
OVERVIEW_Q = re.compile(
    r"tell me about|about the|details|specification|specs|features? of|information|info\b|brief|overview|"
    r"बारे में|जानकारी|माहिती|फीचर|स्पेसिफिकेशन|बद्दल", re.I)


VARIANT_Q = re.compile(r"variant|वेरिएंट|व्हेरियंट|वैरिएंट|\bbase\b|top.?(end|model)|\btrim", re.I)


ADVICE_Q = re.compile(r"which (car|model|one)|suggest|recommend|should i (buy|go|take|get)|suit(s|able)? me|"
                      r"कौन सी (गाड़ी|कार)|कौनसी|कोणती (गाडी|कार)|सुझा|सुचव|सलाह", re.I)
NEEDS_Q = re.compile(r"lakh|लाख|budget|बजट|road|सड़क|रस्ता|गाँव|village|seater|सीटर|family|फैमिली|परिवार|cng|सीएनजी|electric|\bev\b|इलेक्ट्रिक|"
                     r"hybrid|हाइब्रिड|automatic|ऑटोमैटिक|city|शहर|highway|हाईवे|km", re.I)


def _model_tool(state, user_text: str) -> str | None:
    """Two named models and a comparison -> compare_models. One named model and a request for its
    details -> get_model_details (which returns the short spoken brief). Else None (search_faq)."""
    kb = getattr(state, "kb", None)
    if not kb or not hasattr(kb, "named_models"):
        return None
    models = kb.named_models(user_text)
    if not models and ADVICE_Q.search(user_text) and not re.search(r"nexa|arena|नेक्सा|एरीना", user_text, re.I):
        # with a need (budget, seats, roads, fuel) the knowledge base answers first; with none, Riya asks
        return "search_faq" if NEEDS_Q.search(user_text) or PRODUCT_Q.search(user_text) else "none"
    if not models and getattr(state, "last_model", "") and (VARIANT_Q.search(user_text) or OVERVIEW_Q.search(user_text)
                                                             or re.search(r"engine|interior|safety|colou?r|इंजन|रंग", user_text, re.I)):
        models = [state.last_model]  # "tell me its variants" right after talking about a model
    if len(models) == 1 and VARIANT_Q.search(user_text):
        two = COMPARE_Q.search(user_text) or (re.search(r"base|lowest|low.?end|बेस", user_text, re.I)
                                               and re.search(r"top|highest|high.?end|टॉप", user_text, re.I))
        return "compare_variants" if two else "get_model_details"
    if len(models) >= 2 and COMPARE_Q.search(user_text):
        return "compare_models"
    if len(models) == 1 and OVERVIEW_Q.search(user_text) and not re.search(
            r"price|kimat|keemat|कीमत|किंमत|दाम|sunroof|mileage|warranty|वारंटी|माइलेज", user_text, re.I):
        return "get_model_details"
    return None


def forced_tool(state: CallState, user_text: str) -> str | None:
    """Name of the tool the model must call this turn, or None. At most once per user turn."""
    if state.forced_at_turn == state.user_turns:
        return None
    state.last_user_text = user_text
    pick = None
    if (is_safety_issue(user_text) or is_urgent_breakdown(user_text) or HUMAN_REQUEST.search(user_text)) \
            and not state.handoff_done:
        pick = "transfer_to_human"
    elif state.pending and state.user_turns > state.pending_at_turn and is_affirmation(user_text):
        pick = "confirm_booking"
    elif (getattr(state, "pending_change", None) and state.user_turns > state.pending_change_at_turn
          and is_affirmation(user_text, allow_cancel=True)):
        pick = "confirm_booking_change"
    else:
        topic = troubleshooting_topic(user_text)
        if topic and topic not in state.ts_forced and not BOOK_INTENT.search(user_text):
            state.ts_forced.add(topic)
            pick = "get_troubleshooting_steps"
        elif (not BOOK_INTENT.search(user_text) and not state.pending and not getattr(state, "pending_change", None)):
            pick = _model_tool(state, user_text) or ("search_faq" if PRODUCT_Q.search(user_text) else None)
            pick = None if pick == "none" else pick  # advice without needs: Riya asks about their use first
    if pick:
        state.forced_at_turn = state.user_turns
    return pick


def _words(text: str) -> list[str]:
    return [w for w in re.findall(r"[\w\u0900-\u097F]+", text.lower()) if len(w) > 1]


def is_echo(user_text: str, recent_agent_text: str) -> bool:
    """True when the caller's 'speech' is mostly words Riya just said (her voice from the speakers)."""
    u = _words(user_text)
    if len(u) < 3 or not recent_agent_text:
        return False
    a = set(_words(recent_agent_text))
    return sum(1 for w in u if w in a) / len(u) >= 0.7
