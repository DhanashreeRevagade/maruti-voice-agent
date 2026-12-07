"""Latin-script text for the database.

Names and addresses are stored in English letters so they can be searched and matched later,
whatever language the caller spoke. Devanagari (Hindi, Marathi) is transliterated by rule; text
that is already Latin is returned unchanged. Original wording stays only in the call transcript.
"""

from __future__ import annotations

import re

_DEV = re.compile(r"[ऀ-ॿ]")
VOWELS = {"अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o",
          "औ": "au", "ऑ": "o", "ऍ": "e"}
MATRAS = {"ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
          "ॉ": "o", "ॅ": "e"}
CONS = {"क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
        "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
        "प": "p", "फ": "f", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
        "ष": "sh", "स": "s", "ह": "h", "ळ": "l", "क़": "q", "ख़": "kh", "ग़": "g", "ज़": "z", "ड़": "d", "ढ़": "dh",
        "फ़": "f", "य़": "y"}
DIGITS = {ord(c): str(i) for i, c in enumerate("०१२३४५६७८९")}
VIRAMA, ANUSVARA, CHANDRABINDU, NUKTA, VISARGA = "्", "ं", "ँ", "़", "ः"
SPECIAL = {"श्र": "shr", "क्ष": "ksh", "ज्ञ": "gya", "त्र": "tr"}


def _word(w: str) -> str:
    out, i = [], 0
    inherent = []  # True for a consonant that carries the silent inherent "a"
    while i < len(w):
        ch = w[i]
        pair = w[i:i + 2]
        if pair in SPECIAL and (i + 2 >= len(w) or w[i + 2] != NUKTA):
            conj = SPECIAL[pair]
            i += 2
            nxt = w[i] if i < len(w) else ""
            if nxt in MATRAS:
                out.append(conj + MATRAS[nxt]); i += 1
            elif nxt == VIRAMA:
                out.append(conj); i += 1
            else:
                out.append(conj + "a"); inherent.append(len(out) - 1)
            continue
        base = ch + (NUKTA if i + 1 < len(w) and w[i + 1] == NUKTA else "")
        if base in CONS or ch in CONS:
            letter = CONS.get(base) or CONS[ch]
            i += len(base)
            nxt = w[i] if i < len(w) else ""
            if nxt in MATRAS:
                out.append(letter + MATRAS[nxt]); i += 1
            elif nxt == VIRAMA:
                out.append(letter); i += 1
            else:
                out.append(letter + "a"); inherent.append(len(out) - 1)
        elif ch in VOWELS:
            out.append(VOWELS[ch]); i += 1
        elif ch in (ANUSVARA, CHANDRABINDU):
            out.append("n"); i += 1
        elif ch == VISARGA:
            out.append("h"); i += 1
        elif ch in MATRAS:
            out.append(MATRAS[ch]); i += 1
        else:
            out.append(ch.translate(DIGITS)); i += 1
    # the inherent "a" at the end of a word is silent in speech: Piyusha -> Piyush, Sharma -> Sharm is
    # wrong for names that end in ā (written with a matra), which keep their "a": Asha, Neha
    if len(out) > 2 and inherent and inherent[-1] == len(out) - 1 and out[-1].endswith("a") and len(out[-1]) > 1:
        out[-1] = out[-1][:-1]
    return "".join(out)


def latin(text: str) -> str:
    """Devanagari -> Latin letters, word by word. Latin text and digits are left as they are."""
    if not text or not _DEV.search(text):
        return text
    parts = re.split(r"([ऀ-ॿ]+)", text)
    done = "".join(_word(p) if _DEV.match(p) else p for p in parts)
    return " ".join(w[:1].upper() + w[1:] for w in done.split(" "))


def is_latin(text: str) -> bool:
    return not _DEV.search(text or "")
