"""Which language Riya replies in. Decided in code, per call, and deliberately "sticky".

Live-call finding: matching the language of every single message made Riya flip to English
(and to an English-accented voice) whenever a Hindi speaker said one English word or sentence
("Andheri", "Yes", a name). Rule (product decision): Riya never switches on her own. She
continues in the caller's language and switches only when the caller does:
- a clear message of 3+ words in another language (Hindi/Hinglish, English, Marathi), or
- an explicit ask ("speak in English", "Hindi mein bolo", "मराठीत बोला").
- Short replies (1-2 words, names, places, "yes", "ok") never change the language.
"""

from __future__ import annotations

import re

HINGLISH_MARKERS = set("""hai hain kya mujhe mera meri mere karna karni karo kar ko ka ki ke mein me se nahi nahin
aap aapka tum kal aaj parso bhi kitne kitna kab kahan batao bataiye chahiye chahta chahti raha rahi rahe
thanda gaadi gadi haan ji abhi baje par pe hu hoon wala wali kaise kaun kyun lekin aur toh hoga hogi
dhua dikkat nahi theek thik accha acha""".split())

# Words that are Marathi and not Hindi (Devanagari and common romanisations)
MARATHI_MARKERS = set("""आहे आहेत मला माझी माझा माझे माझ्या पाहिजे नाही नको करायची करायचा करायचे आणि तुम्ही
तुमची तुमचा कसा कसे काय होईल झाली झाला गाडीची सांगा बुक उद्या आज सकाळी संध्याकाळी किती
aahe ahe mala majhi majha maza mazi pahije naahi nako karaychi karaycha ani tumhi sanga udya""".split())

ASK_ENGLISH = re.compile(r"\b(in english|speak english|english please|english mein|english me)\b", re.I)
ASK_HINDI = re.compile(r"(hindi (mein|me|please)|in hindi|हिंदी में)", re.I)
ASK_MARATHI = re.compile(r"(marathi|मराठी)", re.I)


def _words(text: str) -> list[str]:
    return [w.strip(".,?!'\"।") .lower() for w in text.split() if w.strip(".,?!'\"।")]


def detect(text: str) -> str | None:
    """'en', 'hi', 'mr' or None (too short or unclear to decide)."""
    words = _words(text)
    if not words:
        return None
    if sum(w in MARATHI_MARKERS for w in words) >= (1 if len(words) <= 4 else 2) and not (
        "है" in words or "हैं" in words or "hai" in words):
        return "mr"
    if re.search(r"[ऀ-ॿ]", text):
        return "hi"
    letters = [c for c in text if c.isalpha()]
    if len(words) < 3 or not letters:
        return None
    hits = sum(w in HINGLISH_MARKERS for w in words)
    if hits == 1 and ("me" in words or "to" in words):
        hits = 0  # "Tell me about the Victoris": "me" alone is English, not Hinglish "mein"
    if hits >= 2 or hits / len(words) >= 0.2:
        return "hi"
    return "en"


def next_lang(current: str, english_streak: int, text: str) -> tuple[str, int]:
    """Returns (reply language, English streak) after the caller's latest message."""
    if ASK_MARATHI.search(text) and re.search(r"(bol|speak|बोल|में|mein|madhe|मध्ये|please)", text, re.I):
        return "mr", 0
    if ASK_HINDI.search(text):
        return "hi", 0
    if ASK_ENGLISH.search(text):
        return "en", 0
    lang = detect(text)
    if lang is None:
        return current, english_streak
    return lang, 0


INSTRUCTION = {
    "en": "Reply in English only, in Latin letters. Do not use Hindi or Devanagari in this reply.",
    "hi": "Reply in Hindi in Devanagari script (car, place and brand names may stay in English). "
          "Use Hindi words (है, नहीं, आप, करूँ), never Marathi (not आहे, मध्ये, तुम्हाला), even "
          "for Mumbai or Pune. Keep Hindi even if the customer's last message had a few English words.",
    "mr": "Reply in Marathi in Devanagari script (car, place and brand names may stay in English). "
          "Use Marathi words, not Hindi (आहे, नाही, तुम्ही, करू का).",
}
TTS_CODE = {"en": "en-IN", "hi": "hi-IN", "mr": "mr-IN"}
