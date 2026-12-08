"""Fact check on every sentence Riya is about to speak (the "claim guard").

Riya may only state facts about Maruti and its cars that a tool returned in this call (the
knowledge base, the booking system). General car knowledge that names no Maruti model ("ADAS helps
you brake in time") is allowed; rules 1-3 below apply only to Maruti-specific sentences, except
unsafe or dangerous verdicts, which always need a source. The prompt says so, but a prompt is a request, not a guarantee. So before any sentence
reaches the voice, code checks it against the text of the tool results of this call:

1. Product facts. A sentence that names a fuel type, engine, gearbox, feature or rating
   (diesel, CNG, hybrid, airbags, NCAP, mileage...) is spoken only if that term appears in a
   tool result of this call. "Maruti has no diesel" is fine only after the knowledge base said so.
2. Safety claims. "Unsafe", "dangerous", "risky" (or "safe") about anything are spoken only if
   a tool result of this call says the same kind of thing (a safety check, a verified rating).
   Riya never invents a safety verdict.
3. Opinions and rankings. "Best", "better", "most popular" are spoken only if a tool result
   uses the same word. Riya never ranks or recommends on her own.
4. Numbers. Prices, mileage, years, km, %, litres, ratings and any large number must match a
   number in the tool results, the caller's own words or the system instructions. Prices may
   be said in lakh or rupees; the value must match an official price within 1%.

Questions to the caller ("Petrol or CNG?") are not claims, so rules 1 and 3 skip them.
A sentence that fails is never spoken: it is replaced, once per reply, by "I don't have
verified information on that, the dealer can confirm", in the reply language, and the blocked
sentence is written to the call transcript for review.
"""

from __future__ import annotations

import re

# canonical term -> spellings (English, Hindi, Marathi, romanised)
FACT_TERMS = {
    "diesel": r"diesel|डीज़ल|डीजल|डिझेल",
    "petrol": r"petrol|पेट्रोल",
    "cng": r"\bcng\b|सीएनजी",
    "hybrid": r"hybrid|हाइब्रिड|हायब्रिड",
    "electric": r"\belectric\b|\bev\b|इलेक्ट्रिक|battery|बैटरी",
    "turbo": r"turbo|टर्बो",
    "automatic": r"automatic|\bamt\b|\bags\b|\bcvt\b|ऑटोमैटिक|ऑटोमेटिक",
    "4x4": r"4x4|allgrip|four.wheel|all.wheel",
    "sunroof": r"sunroof|सनरूफ",
    "adas": r"\badas\b",
    "airbag": r"airbag|एयरबैग|एअरबॅग",
    "ncap": r"ncap|star rating|स्टार रेटिंग",
    "mileage": r"mileage|माइलेज|मायलेज|km per l|kmpl|km/l",
    "warranty": r"warranty|वारंटी|वॉरंटी",
    "engine": r"engine|इंजन|इंजिन",
}
# Other words in a tool result that count as the source for a term. The model says "engine" when the
# source says "2.0 litre strong hybrid"; that is the same fact, so it must not be blocked.
GROUND_ALIASES = {
    "engine": r"litre|\bcc\b|k-?series|z-?series|boosterjet|dual ?jet|\bbhp\b|\bkw\b|\bnm\b|hybrid|e-?cvt|turbo",
    "petrol": r"hybrid|s-?cng|litre",
    "hybrid": r"e-?cvt|smart hybrid|strong hybrid",
    "electric": r"\bev\b|kwh|battery|e vitara",
    "mileage": r"km per|kmpl|km/l|km/kg|range of|arai",
    "automatic": r"\bags\b|\bamt\b|\bcvt\b|e-?cvt|paddle|auto gear",
    "adas": r"emergency braking|lane keep|adaptive cruise|collision",
    "ncap": r"star|ncap",
    "airbag": r"airbag",
}
NEG_SAFETY = re.compile(
    r"unsafe|not safe|dangerous|danger|risky|\brisk\b|hazard|safe नहीं|सुरक्षित नहीं|असुरक्षित|खतरनाक|खतरा|जोखिम|"
    r"सुरक्षित नाही|धोकादायक|धोका|safe nahi|surakshit nahi", re.I)
POS_SAFETY = re.compile(r"\bsafe\b|\bsafer\b|safest|सुरक्षित|safety rating", re.I)
# Only a safety-check or self-help result can back an "unsafe" claim, never an FAQ that happens to
# mention brake pads or theft.
NEG_SAFETY_GROUND = re.compile(r"unsafe|not safe|danger|stop driving|do not drive|don't drive|hazard|"
                               r"safety issue|safety problem|^SAFETY \(status", re.I | re.M)
POS_SAFETY_GROUND = re.compile(r"safety rating|ncap|airbag|star rating|bncap|\besp\b", re.I)
OPINION = re.compile(
    r"\bbest\b|\bbetter\b|\bworst\b|most popular|number one|\bno\. ?1\b|superior|recommend|"
    r"good (option|choice|car|pick)|great (option|choice|car)|\bideal\b|\bsuitable\b|perfect (for|choice)|"
    r"well.suited|handles? .{0,20}(roads?|terrain) well|"
    r"सबसे अच्छ|बेहतर|सर्वश्रेष्ठ|सर्वोत्तम|सबसे बेस्ट|अच्छा option|अच्छी (car|गाड़ी)|बढ़िया option|उपयुक्त|"
    r"सर्वात चांगल|जास्त चांगल|चांगला पर्याय|योग्य पर्याय", re.I)
# "It is better to check with a workshop" is advice to confirm, not a ranking of cars
ADVICE_TO_CHECK = re.compile(
    r"\bbetter to (check|confirm|ask|visit|consult|contact|call)\b|"
    r"(कराना|करना|करवाना|पूछना|देखना|जाना|लेना|संपर्क करना|कन्फर्म करना)\s+(ही\s+)?बेहतर\s+(रहेगा|होगा|है)|"
    r"(विचारणे|विचारा|तपासणे|तपासा|करणे)\s+(हे\s+)?(चांगले|बरे)", re.I)
# A claim is Maruti-specific when it names a model, the brand or "our cars". Only those need a
# verified source; a general explanation ("ADAS helps you brake in time") may come from the
# model's general knowledge. "It / this car" counts as specific when the caller just named a model.
SPECIFIC = re.compile(
    r"s-presso|alto|celerio|wagon ?r|eeco|swift|dzire|brezza|ertiga|victoris|baleno|fronx|vitara|xl6|jimny|invicto|"
    r"maruti|suzuki|\barena\b|\bnexa\b|\bour (cars?|models?|range)\b|\bwe (have|offer|sell)\b|"
    r"हमारी|हमारे|हमारा|आमच्या|आमची|आमचे|आमचा|"
    r"स्विफ्ट|डिज़ायर|ब्रेज़ा|अर्टिगा|बलेनो|फ्रॉन्क्स|विटारा|जिम्नी|इनविक्टो|ऑल्टो|वैगन", re.I)
DEICTIC = re.compile(r"\b(it|its|it's|this car|this model|this one|that car|they)\b|इसमें|इसकी|इसका|इसके|"
                     r"यह car|ये car|यह गाड़ी|इस car|इस गाड़ी|यात|याची|याच्या|याचा|त्यात|हिच्यात", re.I)
PRODUCT = SPECIFIC  # kept for callers that import the old name
UNIT_NUM = re.compile(
    r"(\d[\d,]*(?:\.\d+)?)\s*(lakh|lac|crore|लाख|करोड़|rupees|रुपये|रुपए|km|kmpl|किलोमीटर|किमी|litre|liter|लीटर|"
    r"kg|%|percent|प्रतिशत|years?|साल|वर्ष|वर्षे|airbags?|एयरबैग|star|स्टार|kwh|cc|bhp|hp|nm)", re.I)
RUPEE_NUM = re.compile(r"(?:₹|rs\.?|inr)\s*(\d[\d,]*(?:\.\d+)?)", re.I)
BIG_NUM = re.compile(r"(?<![\d:.])(\d[\d,]{2,}(?:\.\d+)?)(?![\d:])")
MONEY = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(lakh|lac|लाख|crore|करोड़)", re.I)
BYPASS = re.compile(r"bypass|immobili[sz]er|disable (the )?airbag|without (the )?key|hack|jailbreak|"
                    r"airbag (off|band|बंद)|lock (tod|तोड़)", re.I)

FALLBACK = {
    "en": "Sorry, I don't have verified information on that. Our dealer can confirm it for you.",
    "hi": "माफ़ कीजिए, इसकी पक्की जानकारी मेरे पास नहीं है, हमारे dealer आपको सही जानकारी दे सकते हैं।",
    "mr": "क्षमस्व, याची खात्रीशीर माहिती माझ्याकडे नाही, आमचे dealer तुम्हाला योग्य माहिती देतील.",
}

# The same "no verified information" line twice in a row means the caller is stuck. After one, the
# next blocked reply says what happens instead: a person helps (and takes a number if none is logged).
RECOVERY = {
    "en": "I'm sorry, I'm not being much help here. Let me get a person to help you: please tell me your mobile number so a specialist can call you back.",
    "hi": "माफ़ कीजिए, मैं यहाँ ठीक से मदद नहीं कर पा रही हूँ। मैं आपके लिए किसी व्यक्ति से बात करवाती हूँ, कृपया अपना मोबाइल नंबर बताइए ताकि हमारे विशेषज्ञ आपको कॉल कर सकें।",
    "mr": "क्षमस्व, मी इथे नीट मदत करू शकत नाही. मी तुमच्यासाठी एखाद्या व्यक्तीशी बोलणे करून देते, कृपया तुमचा मोबाइल नंबर सांगा म्हणजे आमचे तज्ज्ञ तुम्हाला कॉल करतील.",
}
RECOVERY_LOGGED = {
    "en": "I'm sorry for the trouble. Your request is already with our support team and a specialist will call you back soon. If the car is unsafe, please stop driving and call roadside assistance on 1800-102-1800.",
    "hi": "असुविधा के लिए माफ़ कीजिए। आपका अनुरोध हमारी सपोर्ट टीम के पास दर्ज है और हमारे विशेषज्ञ जल्द ही आपको कॉल करेंगे। अगर गाड़ी सुरक्षित नहीं लग रही तो कृपया उसे चलाना बंद करें और रोडसाइड असिस्टेंस 1800-102-1800 पर कॉल करें।",
    "mr": "त्रासाबद्दल क्षमस्व. तुमची विनंती आमच्या सपोर्ट टीमकडे नोंदवली आहे आणि आमचे तज्ज्ञ लवकरच तुम्हाला कॉल करतील. गाडी सुरक्षित वाटत नसेल तर कृपया ती चालवणे थांबवा आणि रोडसाइड असिस्टन्स 1800-102-1800 वर कॉल करा.",
}

# When a result card is already on the caller's screen but a sentence cannot be spoken, say so
# instead of "I have no verified information": the information was found.
ON_SCREEN = {
    "en": "I can't confirm that part, but the verified details are on your screen. Which part should I explain?",
    "hi": "इस हिस्से की पुष्टि मैं नहीं कर सकती, पर सत्यापित जानकारी आपकी स्क्रीन पर है। कौन सा हिस्सा समझाऊँ?",
    "mr": "या भागाची खात्री मी देऊ शकत नाही, पण पडताळलेली माहिती तुमच्या स्क्रीनवर आहे. कोणता भाग सांगू?",
}


def _num(s: str) -> float | None:
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return None


def _money_values(text: str) -> list[float]:
    out = []
    for n, unit in MONEY.findall(text):
        v = _num(n)
        if v is not None:
            out.append(v * (1e7 if unit.lower() in ("crore", "करोड़") else 1e5))
    for n in RUPEE_NUM.findall(text):
        v = _num(n)
        if v is not None and v >= 1000:
            out.append(v)
    for n in re.findall(r"\d{1,2}(?:,\d{2})+,\d{3}|\d{6,}", text):  # 5,83,900 / 583900
        v = _num(n)
        if v is not None:
            out.append(v)
    return out


def _numbers(text: str) -> set[str]:
    nums = set()
    for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text):
        v = _num(n)
        if v is not None:
            nums.add(f"{v:g}")
    return nums


class Grounding:
    """What Riya may state in this reply: tool results of the call, plus (for numbers only) the
    caller's words and the system instructions."""

    def __init__(self, tool_text: str, other_text: str = "", user_text: str = "", last_user: str = ""):
        # digits the caller said in Devanagari (९४२२३ १२३४५) count the same as 94223 12345: Riya reads a
        # number back in Latin digits, and that must not look like a number nobody gave her
        dev = {ord(c): str(i) for i, c in enumerate("०१२३४५६७८९")}
        tool_text, other_text, user_text = (x.translate(dev) for x in (tool_text, other_text, user_text))
        self.tool = tool_text.lower()
        self.terms = {t for t, rx in FACT_TERMS.items()
                      if re.search(rx + ("|" + GROUND_ALIASES[t] if t in GROUND_ALIASES else ""), self.tool, re.I)}
        self.nums = _numbers(tool_text) | _numbers(other_text) | _numbers(user_text)
        self.money = _money_values(tool_text)
        self.user_money = _money_values(user_text)  # the caller's own budget ("under 6 lakh") may be repeated
        # digits with spaces/commas removed, so a phone or registration read back in groups matches
        allt = " ".join((tool_text, other_text, user_text))
        self.digit_blob = "|".join(re.findall(r"\d+", re.sub(r"(?<=\d)[\s,-]+(?=\d)", "", allt)))
        self.neg_safety = bool(NEG_SAFETY_GROUND.search(self.tool)) or bool(BYPASS.search(user_text or ""))
        self.pos_safety = bool(POS_SAFETY_GROUND.search(self.tool))
        self.topic_specific = bool(SPECIFIC.search(last_user or ""))
        self.phone_blob = self.digit_blob  # numbers the caller or a tool said (phones, refs)
        self.last_terms: list[str] = []  # fact terms of the latest sentence that named one ("It is ..." follows it)

    def specific(self, sentence: str) -> bool:
        """Is this sentence about a particular Maruti car or Maruti itself?"""
        return bool(SPECIFIC.search(sentence)) or (self.topic_specific and bool(DEICTIC.search(sentence)))


NEARER = re.compile(r"\b(nearer|nearest|closer|closest)\b|जवळ(चे|चा|ची|ील)|नज़दीकी|नजदीकी|ज्यादा पास|ज़्यादा पास", re.I)
NEARER_OK = re.compile(r"nearest (dealer|showroom|workshop|centre|center)\b(?! (is|at))|which (centre|area)|where do you live|आप कहाँ", re.I)


def _centre_names() -> list[str]:
    from .usecases.slots import CENTRES
    return sorted({c for cs in CENTRES.values() for c in cs})


_CENTRE_NAMES = _centre_names()


# "on every variant" is a fact of its own: the source has to say it about the same feature (her test 8 Dec:
# "the official page confirms this feature across the range" for a sunroof whose variants are not stated).
ALL_VARIANTS = re.compile(r"across the (whole |entire )?(range|line.?up)|(all|every) (the )?(variants?|trims?|versions?)|"
                          r"standard (on|across|in) (all|every)|सभी (variants?|वेरिएंट|मॉडल)|हर (variant|वेरिएंट)|"
                          r"सगळ्या (variants?|व्हेरिएंट)|सर्व (variants?|व्हेरिएंट)", re.I)
ALL_VARIANTS_GROUND = re.compile(r"across the (whole |entire )?range|standard|all variants|every variant|(all|every) (trim|version)", re.I)


def _all_variants_grounded(sentence: str, g: "Grounding") -> bool:
    terms = [rx for t, rx in FACT_TERMS.items() if re.search(rx, sentence, re.I)] or g.last_terms
    for line in g.tool.splitlines():
        for part in re.split(r"(?<=[.;])\s+", line):
            if ALL_VARIANTS_GROUND.search(part) and (not terms or any(re.search(rx, part, re.I) for rx in terms)):
                return True
    return False


def check(sentence: str, g: Grounding) -> str | None:
    """None if the sentence may be spoken, else the reason it is blocked."""
    s = sentence.strip()
    if not s:
        return None
    is_question = s.rstrip(" \"'").endswith("?")
    low = s.lower()
    if NEARER.search(low) and not NEARER_OK.search(low) and any(c.lower() in low for c in _CENTRE_NAMES):
        return "claim that a centre is nearer without knowing where the caller lives"
    if NEG_SAFETY.search(low) and not g.neg_safety:
        return "unverified safety claim"
    specific = g.specific(s)
    if SPECIFIC.search(s):
        g.topic_specific = True  # "It has ..." in the next sentence is about the same car
    if POS_SAFETY.search(low) and not NEG_SAFETY.search(low) and not g.pos_safety and not is_question and specific:
        return "unverified safety claim"
    if not is_question and (specific or g.topic_specific):
        # while the caller is asking about Maruti cars, any "best / good option" is about them
        m = OPINION.search(ADVICE_TO_CHECK.sub(" ", low))
        if m and m.group(0).lower() not in g.tool:
            return f"opinion or ranking not in the verified facts ({m.group(0)})"
    named = [rx for t, rx in FACT_TERMS.items() if re.search(rx, low, re.I)]
    if not is_question and (specific or g.topic_specific) and ALL_VARIANTS.search(low) and not _all_variants_grounded(low, g):
        return "claim about every variant not in the verified facts"
    if named:
        g.last_terms = named
    if not is_question and specific:
        for term, rx in FACT_TERMS.items():
            if re.search(rx, low, re.I) and term not in g.terms:
                return f"product fact not looked up in this call ({term})"
    # numbers: money first (lakh / rupees), then any other number with a unit, then big numbers
    for v in _money_values(s):
        digits = f"{v:.0f}"
        if re.fullmatch(r"[6-9]\d{9}", digits) or (len(digits) >= 6 and digits in g.digit_blob):
            continue  # a mobile number or reference the caller or a tool gave, not a price
        if not any(abs(v - m) <= 0.01 * m for m in g.money + g.user_money):
            return f"price not in the verified facts ({v:g})"
    for n, unit in UNIT_NUM.findall(s):
        if unit.lower() in ("lakh", "lac", "लाख", "crore", "करोड़"):
            continue  # checked as money above
        v = _num(n)
        if v is not None and f"{v:g}" not in g.nums:
            return f"number not in the verified facts ({n} {unit})"
    for n in BIG_NUM.findall(s):
        v = _num(n)
        digits = re.sub(r"\D", "", n.split(".")[0])
        if v is not None and v >= 100 and f"{v:g}" not in g.nums and not any(abs(v - m) <= 0.01 * m for m in g.money) \
                and not (len(digits) >= 4 and digits in g.digit_blob):
            return f"number not in the verified facts ({n})"
    return None


SENTENCE_END = re.compile(r"([.!?।]+[\"')]*)(\s+|$)")


def split_ready(buf: str) -> tuple[list[str], str]:
    """Split off complete sentences; return (sentences, remainder)."""
    out, last = [], 0
    for m in SENTENCE_END.finditer(buf):
        if re.search(r"(?i)\b(rs|no|dr|mr|mrs|ms|st|approx|vs)$", buf[last:m.start()]):
            continue  # "Rs. 5,83,900" is not the end of a sentence
        if m.end(1) == len(buf) and not m.group(2):
            break  # end mark at the very end: wait, more may follow ("5." of "5.84")
        out.append(buf[last:m.end()])
        last = m.end()
    return out, buf[last:]


# --- never assume the caller's gender -------------------------------------------------------------
# Riya speaks of herself in the feminine ("मैं कर सकती हूँ"), but a verb that addresses the caller ("आप
# चाहती हैं") must not be feminine: the polite plural masculine form is the neutral one in Hindi.
_FEM_SWAPS = [
    (re.compile(r"([ऀ-ॿ]+)ती (हैं|हो|थीं|है)(?![ऀ-ॿ])"), lambda m: f"{m.group(1)}ते " + {"थीं": "थे", "है": "हैं"}.get(m.group(2), m.group(2))),
    (re.compile(r"रही (हैं|हो|थीं)"), lambda m: "रहे " + ("थे" if m.group(1) == "थीं" else m.group(1))),
    (re.compile(r"([ऀ-ॿ]+)ेंगी"), lambda m: f"{m.group(1)}ेंगे"),
    (re.compile(r"([ऀ-ॿ]+)ई (हैं|हो|थीं)(?![ऀ-ॿ])"), lambda m: f"{m.group(1)}ए " + ("थे" if m.group(2) == "थीं" else m.group(2))),
]
_CALLER_CLAUSE = re.compile(r"आप[^।,?!.\n]{0,60}")
_SELF_WORDS = re.compile(r"\b(मैं|मुझे|मेरी|मेरा|हम)\b")
_HONORIFIC_F = re.compile(r",?\s*\b(?:sir\s*(?:or|/)\s*madam|madam\s*(?:or|/)\s*sir|sir|madam|ma'am|maam|mam)\b|\s*(?:सर|मैडम|मैम|मॅडम)(?![ऀ-ॿ])", re.I)


def neutral_caller(sentence: str) -> str:
    """Rewrite feminine verbs that address the caller ("आप कर रही हैं") to the neutral polite form and
    drop "madam". Riya's own feminine forms ("मैं कर सकती हूँ") are left alone."""
    out = _HONORIFIC_F.sub("", sentence)

    def fix(m: re.Match) -> str:
        clause = m.group(0)
        if _SELF_WORDS.search(clause) or "हूँ" in clause or "हूं" in clause:
            return clause
        for rx, rep in _FEM_SWAPS:
            clause = rx.sub(rep, clause)
        return clause

    return _CALLER_CLAUSE.sub(fix, out)
