"""Deterministic guards that decide, in code, when the model MUST call a specific tool.

Why: in testing, Sarvam 105B sometimes narrates ("let me check", "your booking is done") instead
of calling the tool. For the few moments where a missed call is costly (a safety complaint, a
caller saying yes to a read-back, a stuck car, a known troubleshooting topic), code forces the
tool call for that turn. Everything else stays free-form.
"""

from __future__ import annotations

import re

from .usecases.base import CallState
from .usecases.slots import norm_phone, phone_runs
from .usecases.troubleshooting import safety_level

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
    r"|(human|real person|insaan|इंसान|एजेंट)\b.{0,20}(se baat|से बात|chahiye|चाहिए|please|now|abhi|अभी)"
    r"|someone (who|that) (can|could|will|would)\b|(kisi|koi) (insaan|aadmi|person|se)\b.{0,15}(baat|bol)|"
    r"\b(have|get|ask|need|want) (someone|somebody|a person|an? (agent|executive|specialist))\b.{0,12}\bcall\b|"
    r"\bcall me back\b(?!.{0,40}\b(buy|new|price|variant|showroom|purchase)\b)|"
    r"mujhe call (karo|kariye|kijiye)|मुझे (कॉल|फोन) (करो|करें|कीजिए)|मला (कॉल|फोन) कर|"
    r"कोणाशी बोल|किसी से बात|कोई (इंसान|व्यक्ति)|कोणीतरी.{0,15}(मदत|बोल)|कोई.{0,12}(मदद|बात) कर|(मदद|help) कर (सके|सकता|सकती)",
    re.I,
)

# Product fact questions: the knowledge base must be searched before any answer
PRODUCT_Q = re.compile(
    r"personal (data|details|information)|privacy|data (stored|saved|safe)|delete my (data|details)|true value|used car|alto 800|super carry|diesel|petrol|\bcng\b|hybrid|electric|\bev\b|mileage|average|variant|feature|airbag|ncap|safety|safe\b|"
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
    r"tell me about|know about|talk about|details|specification|specs|features? of|information|info\b|brief|overview|"
    r"बारे में|जानकारी|माहिती|फीचर|स्पेसिफिकेशन|बद्दल", re.I)


VARIANT_Q = re.compile(r"variant|वेरिएंट|व्हेरियंट|वैरिएंट|\bbase\b|top.?(end|model)|\btrim", re.I)


ADVICE_Q = re.compile(r"which (car|model|one)|suggest|recommend|should i (buy|go|take|get)|suit(s|able)? me|"
                      r"कौन सी (गाड़ी|कार)|कौनसी|कोणती (गाडी|कार)|सुझा|सुचव|सलाह", re.I)
NEEDS_Q = re.compile(r"lakh|लाख|budget|बजट|road|सड़क|रस्ता|गाँव|village|seater|सीटर|family|फैमिली|परिवार|cng|सीएनजी|electric|\bev\b|इलेक्ट्रिक|"
                     r"hybrid|हाइब्रिड|automatic|ऑटोमैटिक|city|शहर|highway|हाईवे|km", re.I)


def _only_name(user_text: str, model: str) -> bool:
    """True when the turn is just the car name, with at most yes/ok words around it."""
    pattern = r"\W*".join(re.escape(ch) for ch in re.sub(r"[^A-Za-z0-9]", "", model))
    rest = re.sub(pattern, " ", user_text or "", flags=re.I)
    if model == "Grand Vitara":
        rest = re.sub(r"vitara", " ", rest, flags=re.I)
    return all(FILLER_WORD.match(w) for w in re.findall(r"[\w\u0900-\u097F]+", rest))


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
    if not models and getattr(state, "last_model", "") and len(user_text.split()) <= 12 and (VARIANT_Q.search(user_text) or OVERVIEW_Q.search(user_text)
                                                             or re.search(r"engine|interior|safety|colou?r|इंजन|रंग", user_text, re.I)):
        models = [state.last_model]  # "tell me its variants" right after talking about a model
    if len(models) == 1 and _only_name(user_text, models[0]):
        # A bare car name ("Brezza") outside a test drive or service booking: the verified brief, never the
        # model's own words (eval 8 Dec: a bare "Brezza" got "no verified info" after an unchecked sentence).
        recent = " ".join(getattr(state, "said", [])[-4:-1])
        if not (TEST_DRIVE_WORDS.search(recent) or SERVICE_WORDS.search(recent)):
            return "get_model_details"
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


def note_user_text(state: CallState, user_text: str) -> None:
    """Remember what the caller said (once per turn): which centre they named, and whether the
    number they just gave was a real mobile number."""
    if state.noted_turn == state.user_turns and state.said and state.said[-1] == user_text:
        return
    state.noted_turn = state.user_turns
    state.said.append(user_text)
    del state.said[:-40]
    runs = phone_runs(user_text)
    if runs:
        state.phone_invalid_pending = not any(norm_phone(r) for r in runs)


SERVICE_WORDS = re.compile(r"\bservic(e|ing)\b|सर्विस|pick ?up|\bdrop\b", re.I)
TEST_DRIVE_WORDS = re.compile(r"test.?drive|टेस्ट ड्राइव|टेस्ट ड्राईव", re.I)


def drop_stale_pending(state: CallState, user_text: str) -> None:
    """A booking waiting for a yes belongs to what the caller was just asked about. If they now
    move to another kind of booking, the old one is dropped so a later "yes" can never confirm it."""
    p = state.pending
    if not p or is_affirmation(user_text):
        return
    kind = p.get("kind")
    if (kind != "service" and SERVICE_WORDS.search(user_text) and not TEST_DRIVE_WORDS.search(user_text)) or (
            kind != "test_drive" and TEST_DRIVE_WORDS.search(user_text) and not SERVICE_WORDS.search(user_text)):
        state.pending = None


def _slot_question(state: CallState, user_text: str) -> bool:
    """The caller names a day or a part of the day for a service or test drive and has named a centre:
    the slot tool must run, the model must never list times from its own head."""
    from .usecases import slots as _slots
    when = (_slots.part_of_day(user_text) or _slots.date_from_words(user_text)
            or re.search(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}(?::\d{2})?\s*(?:baje|am|pm|a\.m\.|p\.m\.)|\d\s*बजे", user_text, re.I))
    if state.pending or not when:
        return False
    if not (SERVICE_WORDS.search(user_text) or TEST_DRIVE_WORDS.search(user_text)) or is_affirmation(user_text):
        return False
    heard = " ".join(state.said[-6:]).lower()
    return any(c.lower() in heard for cs in _slots.CENTRES.values() for c in cs)


def forced_tool(state: CallState, user_text: str) -> str | None:
    """Name of the tool the model must call this turn, or None. At most once per user turn."""
    note_user_text(state, user_text)
    drop_stale_pending(state, user_text)
    if state.forced_at_turn == state.user_turns:
        # Same turn, next step: the forced slot check found the requested time free and the caller already gave
        # a number, so the read-back (prepare tool) follows at once instead of re-asking details.
        nxt = state.prepare_next
        if nxt and not state.pending and any(norm_phone(r) for t in state.said for r in phone_runs(t)):
            state.prepare_next = ""
            return nxt
        return None
    state.last_user_text = user_text
    pick = None
    level = safety_level(user_text)
    nxt, state.prepare_next = state.prepare_next, ""
    if nxt and not state.pending and any(norm_phone(r) for t in state.said for r in phone_runs(t)):
        pick = nxt  # time is free and the caller already gave a number: no second "is this correct?" round
    elif state.handoff_wait and not state.handoff_done and any(norm_phone(r) for r in phone_runs(user_text)):
        pick = "transfer_to_human"  # the caller gave the number a callback was waiting for
    elif level in ("emergency", "warning", "mild") and ("safety" not in state.ts_forced or state.user_turns - state.safety_turn >= 3):
        # once per topic, not once per call: a long call can raise a new safety problem later
        state.ts_forced.add("safety")
        state.safety_turn = state.user_turns
        state.emergency = level == "emergency" or state.emergency
        pick = "get_troubleshooting_steps"  # safe guidance first, then the offer of a person
    elif HUMAN_REQUEST.search(user_text) and not state.handoff_done:
        pick = "transfer_to_human"
    elif state.pending and state.user_turns > state.pending_at_turn and is_affirmation(user_text):
        pick = "confirm_booking"
    elif (getattr(state, "pending_change", None) and state.user_turns > state.pending_change_at_turn
          and is_affirmation(user_text, allow_cancel=True)):
        pick = "confirm_booking_change"
    elif _slot_question(state, user_text):
        pick = "check_service_slots" if SERVICE_WORDS.search(user_text) and not TEST_DRIVE_WORDS.search(user_text) else "check_test_drive_slots"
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


# Sounds that speech recognition turns into a "word" from noise, a breath or Riya's own voice on the
# speakers. They carry nothing to answer, so Riya never replies to them (the 8 Dec "talking to herself" call:
# "Yes.", "Ah.", "Un." each got a full reply).
NOISE_ONLY = re.compile(
    r"^\W*(?:(?:a+h*|u+h*|u+m+|u+n+h?|hm+|m+h?m*|o+h|e+h|er+m?|huh|अ+ं*|आ+ं*|उ+ं*|ऊ+ं*|ह+म्+|हं+|हम्म+|ओह)\W*)+$", re.I)
# A bare acknowledgement: fine as an answer to a question, but never a new turn on its own while Riya is talking
BACKCHANNEL = re.compile(
    r"^\W*(?:yes|yeah|yep|ok(?:ay)?|right|sure|hmm+|haan?|ha|ji|जी|हाँ|हां|हा|ओके|ठीक|achha|अच्छा|हो)\W*$", re.I)


# Speech-to-text fills silence or room noise with a lone "However," (8 Dec call: five times in one call).
STT_FILLER = re.compile(r"^\W*(?:i\W+)?however\W*$", re.I)


def is_noise(user_text: str) -> bool:
    return bool(NOISE_ONLY.match(user_text or "")) or bool(STT_FILLER.match(user_text or "")) or not _words(user_text or "") and not re.search(r"\d", user_text or "")


def is_stray_backchannel(user_text: str, agent_speaking: bool, since_stop: float, last_agent_text: str) -> bool:
    """A bare "yes"/"ok" heard while Riya is still talking (or right after) that answers no question of hers.
    Usually her own voice or the room; a real "yes" to her question comes after her question mark."""
    if not BACKCHANNEL.match(user_text or ""):
        return False
    asked = (last_agent_text or "").rstrip().endswith(("?", "।?")) or "?" in (last_agent_text or "")[-120:]
    return (agent_speaking or since_stop < 1.5) and not asked


FILLER_WORD = re.compile(r"^(?:yes|yeah|yep|ok(?:ay)?|right|sure|hmm+|haan?|ha|ji|i|so|and|जी|हाँ|हां|हा|ओके|ठीक|achha|अच्छा|हो)$", re.I)
CAR_QUESTION = re.compile(r"model|\bcars?\b|vehicle|which one|गाड़ी|गाडी|कार|मॉडल|मोडल", re.I)


# Words that make a short turn a clear request about the car ("Brezza test drive", "Swift ki kimat").
CLEAR_CAR_INTENT = re.compile(
    r"book|test|drive|price|cost|kimat|keemat|कीमत|किंमत|daam|दाम|about|detail|feature|compare|\bvs\b|versus|want|need|"
    r"chahiye|chahie|चाहिए|चाहिये|hawi|havi|हवी|pahije|पाहिजे|buy|kharid|khareed|खरीद|घ्याय|lena|leni|लेनी|लेना|service|सर्विस|"
    r"mileage|माइलेज|sunroof|variant|colou?r|tell|bata|बता|sang|सांग|interested|like|prefer|pasand|पसंद|instead|switch|change|"
    r"badal|बदल|not|nahi|नहीं|नको|mileage|engine|safety|boot|cng|automatic|electric|hybrid|diesel|petrol|"
    r"info|माहिती|बद्दल|जानकारी|jankari|baare|बारे|द्या|दीजिए|दीजिये|दो\b|dijiye|do\b|dikhao|दिखा|show|kaisi|kaisa|कैसी|कैसा|कशी|कसा|"
    r"my|mera|meri|मेरी|मेरा|माझी|माझा|own|have|hai\b|है|\bis\b|it'?s|\bgot\b|\bwas\b|\b(?:19|20)\d\d\b|model|year|saal|साल|वर्ष", re.I)


def phantom_model(user_text: str, named_models, last_agent_text: str, earlier_text: str) -> tuple[str, str] | None:
    """A car name that speech-to-text may have invented. The model names are boosted as key terms, so a short
    "yeah", a noise or unclear words can come back as a car name (live call 8 Dec 2026, 12:17 PM IST: "Brezza.
    Yeah." for "yeah"; her report the same day: unclear words turn into car names).

    Rule: a car name that was not clearly said and was not already in the call is confirmed before it is used.
    Applies to a short turn (at most 5 words) with one model name that was not mentioned earlier in the call, when
    Riya's last question was not about the car and the other words make no clear request about it.
    Returns ("strip", rest) when only yes/ok words remain (answer that), ("confirm", note) when Riya must ask
    "did you mean ...?" before using the name, else None (the name is used as said)."""
    text = (user_text or "").strip()
    models = named_models(text) if text else []
    if len(models) != 1 or len(text.split()) > 5:
        return None
    model = models[0]
    if CAR_QUESTION.search((last_agent_text or "")[-160:]):
        return None
    flat = lambda t: re.sub(r"[^a-z0-9]", "", (t or "").lower())  # noqa: E731
    if model == "e VITARA" and "evitara" in flat(earlier_text) or flat(model) in flat(earlier_text) or \
            model == "Grand Vitara" and "vitara" in flat(earlier_text):
        return None
    pattern = r"\W*".join(re.escape(ch) for ch in re.sub(r"[^A-Za-z0-9]", "", model))
    rest = re.sub(pattern, " ", text, flags=re.I)
    if model == "Grand Vitara":
        rest = re.sub(r"vitara", " ", rest, flags=re.I)
    if CLEAR_CAR_INTENT.search(rest):
        return None  # "Brezza test drive", "Swift ki kimat": a clear request, used as said
    rest_words = [w for w in re.findall(r"[\w\u0900-\u097F]+", rest)]
    yes_words = [w for w in rest_words if FILLER_WORD.match(w) and w.lower() not in ("i", "so", "and")]
    if rest_words and len(yes_words) == len([w for w in rest_words if w.lower() not in ("i", "so", "and")]) and yes_words:
        return "strip", " ".join(yes_words).strip()
    return "confirm", (f"{text} [speech recognition is unsure: the caller may not have said {model}. It was not "
                       f"mentioned before and was not asked about. Do not use or switch to {model} yet; briefly ask "
                       f"whether they meant the {model}, then continue with your last question.]")


YES_ONLY_WORD = re.compile(r"^(?:yes|yeah|yep|ya|ok(?:ay)?|right|sure|please|fine|haan?|ha|ji|hm+|जी|हाँ|हां|हा|हो|ओके|ठीक|है|achha|अच्छा|thik|theek|hai|chalega|चलेगा|bilkul|बिल्कुल|हो|होय|चालेल)$", re.I)
EITHER_OR = re.compile(r"\bor\b|\bya\b|(?<![\u0900-\u097F])(?:या|किंवा)(?![\u0900-\u097F])", re.I)
YES_NO_OR = re.compile(r"\bor (?:would|do|should|shall|is|if|not|no|anything|something|another|a different|change)\b|"
                       r"या (?:नहीं|कुछ और|कोई और|दूसरा|बदल)|किंवा (?:नाही|दुसर)", re.I)
OPEN_Q = re.compile(r"\b(?:which|what|when|where|kaun|kaunsa|kis|kab|kahan|kya time)\b|कौन|किस|कब|कहाँ|कहां|कोणत|कधी|कुठे|"
                    r"\b(?:date|time|day|city|centre|center|name|number|model)\b|तारीख|दिन|समय|टाइम|शहर|नाम|नाव|नंबर|वेळ|मॉडल", re.I)


def bare_yes_to_choice(user_text: str, last_agent_text: str, pending: bool = False) -> bool:
    """A plain yes/ok to a question that needs a choice or a detail (either/or, date, time, city, name).
    It picks nothing: Riya must ask which one (her live test 8 Dec: "yes" to "which date?" booked the first
    date; "yes" to "test drive or showroom visit?" chose the test drive). A yes to a single yes/no offer,
    or to a booking read-back, still counts."""
    words = re.findall(r"[\w\u0900-\u097F]+", user_text or "")
    if pending or not words or len(words) > 4 or not all(YES_ONLY_WORD.match(w) for w in words):
        return False
    text = (last_agent_text or "").strip()
    if "?" not in text:
        return False
    head = text[:text.rindex("?")]
    q = re.split(r"[.!?।]\s+", head)[-1]
    if YES_NO_OR.search(q):
        return False  # "Is 10 AM okay, or would you like another time?" - yes means 10 AM
    return bool(EITHER_OR.search(q) or OPEN_Q.search(q))


CHOICE_NOTE = ("The caller only said yes/ok. Riya's last question needed a choice or a detail, so this yes chooses "
               "nothing: do not pick an option, date, time, city or any detail for them and do not call a tool. "
               "Briefly ask which one they want, repeating the options if there were any.")


def is_echo(user_text: str, recent_agent_text: str) -> bool:
    """True when the caller's 'speech' is mostly words Riya just said (her voice from the speakers)."""
    u = _words(user_text)
    if len(u) < 3 or not recent_agent_text:
        return False
    a = set(_words(recent_agent_text))
    return sum(1 for w in u if w in a) / len(u) >= 0.7
