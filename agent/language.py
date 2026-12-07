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
MARATHI_MARKERS = set("""आहे आहेत आहात होते होता होती मला मी माझी माझा माझे माझ्या माझं तुला तुझं तुझी तू तुम्ही तुमची तुमचा
तुमचं तुमच्या पाहिजे नाही नको नाहीये करायची करायचा करायचे करून करा करू टाका आणि पण असेल असं असे कसा कसे कसं
काय काही काहीच होईल झाली झाला झालं गाडीची सांगा सांगू उद्या सकाळी संध्याकाळी किती कधी कुठे इथे तिथे त्यात
त्याचा त्याची ह्या हे ते आम्ही आमची आमचा बोला बोलतेय बोलते कळत कळलं समजलं समजायला ठेवा द्या घ्या येईल जाईल
मध्ये साठी वाजता होय नक्की बरोबर चालेल
aahe ahe mala majhi majha maza mazi pahije naahi nako karaychi karaycha ani tumhi sanga udya kay kasa
kuthe kadhi hoil zala zali karun taka asel chalel chalte chalto haa hoy mhanje mhanaje sangu sangaal
bolu shakta shakte kara karto karte ghyaycha ghyaychi pahaycha pahaychi""".split())

# Words that are Hindi and not Marathi
HINDI_MARKERS = set("""है हैं हूँ हूं था थी थे मुझे मेरा मेरी मेरे मैं तुम्हें आपका आपकी आपके क्या चाहिए चाहते चाहती
बताइए बताओ बताएं करना करनी करो कीजिए दीजिए रहा रही रहे गया गई गए को के की में से भी और
लेकिन वो यह कितना कितनी कब कहाँ कहां कैसे क्यों अभी नहीं सकते सकती सकता होगा होगी वाला वाली
पर लिए बात""".split())

ASK_ENGLISH = re.compile(r"\b(in english|speak english|english please|english mein|english me|english madhe)\b|इंग्लिश में|इंग्रजीत", re.I)
ASK_HINDI = re.compile(r"(hindi (mein|me|please|madhe)|in hindi|हिंदी में|हिंदीत|हिंदी मध्ये)", re.I)
ASK_MARATHI = re.compile(r"(marathi|मराठी)", re.I)


def _words(text: str) -> list[str]:
    return [w.strip(".,?!'\"।") .lower() for w in text.split() if w.strip(".,?!'\"।")]


def detect(text: str) -> str | None:
    """The language the caller is speaking: 'en', 'hi', 'mr', or None when the message is too
    short or too mixed to tell (then the current language stays).

    Devanagari: Marathi and Hindi share the script, so count words that belong to only one of
    them. Latin: English unless several romanised Hindi (Hinglish) or Marathi words appear.
    Messages under 3 words decide only through a word that belongs to one language ("नाही" is
    Marathi, "नहीं" is Hindi); "हो", "हां", "ok", names and places never change the language.
    """
    words = _words(text)
    if not words:
        return None
    if re.search(r"[ऀ-ॿ]", text):
        mr = sum(w in MARATHI_MARKERS for w in words)
        hi = sum(w in HINDI_MARKERS for w in words)
        if len(words) < 3 and not ((mr and not hi) or (hi and not mr)):
            return None  # "हो", "हां", "ठीक", a name: words both languages use
        if mr > hi:
            return "mr"
        if hi > mr:
            return "hi"
        return None
    letters = [c for c in text if c.isalpha()]
    if len(words) < 3 or not letters:
        return None
    hits = sum(w in HINGLISH_MARKERS for w in words)
    mr_hits = sum(w in MARATHI_MARKERS for w in words)
    if hits == 1 and ("me" in words or "to" in words):
        hits = 0  # "Tell me about the Victoris": "me" alone is English, not Hinglish "mein"
    if mr_hits >= 2 and mr_hits > hits:
        return "mr"
    if hits >= 2 or hits / len(words) >= 0.2:
        return "hi"
    return "en"


def explicit_lang(text: str) -> str | None:
    """The language the caller asked for in words ("speak English", "Hindi mein bolo", "मराठीत बोला")."""
    if ASK_MARATHI.search(text) and re.search(r"(bol|speak|बोल|में|mein|madhe|मध्ये|please)", text, re.I):
        return "mr"
    if ASK_HINDI.search(text):
        return "hi"
    if ASK_ENGLISH.search(text):
        return "en"
    return None


GREETING = re.compile(r"^\W*(hi+|hello+|hey+|hii+|good (morning|afternoon|evening))( there)?\W*$", re.I)


def decide(st, text: str) -> str:
    """Reply language for this turn, with hysteresis so Riya does not flip on a stray sentence.

    - the first message of the call decides at once (the greeting was only a default);
    - after that a different language is adopted only when the caller asks for it, writes a clear long
      message (8+ words) in it, or is detected in it twice in a row;
    - short, mixed or unclear messages never change it.
    """
    text = (text or "").strip()
    asked = explicit_lang(text)
    if asked:
        st.lang_pending = ""
        st.lang_locked = True
        return asked
    if not st.lang_locked and GREETING.match(text):
        # a bare Latin "hi" or "hello" is answered in English (the call is not locked yet, so the
        # next real message can still set the language)
        return "en"
    found = detect(text)
    if found is None or found == st.reply_lang:
        if found is not None:
            st.lang_locked = True
        st.lang_pending = ""
        return st.reply_lang
    if not st.lang_locked or len(_words(text)) >= 8 or st.lang_pending == found:
        st.lang_pending = ""
        st.lang_locked = True
        return found
    st.lang_pending = found
    return st.reply_lang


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
