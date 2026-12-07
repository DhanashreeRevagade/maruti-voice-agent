"""What the voice should say, as opposed to what is written on screen.

The text-to-speech voice spells out hyphenated words ("64-colour" -> "six four c o l o u r"), reads
some car names wrongly, and reads a number split by "and" as two numbers. This only changes the
audio text; the transcript and the page keep the original wording.
"""

from __future__ import annotations

import re

# car names the voice mispronounces -> a spelling it reads correctly
NAMES = [
    (re.compile(r"\bFronx\b", re.I), "Fronks"),
    (re.compile(r"\bS-?Presso\b", re.I), "Spresso"),
    (re.compile(r"\bVITARA\b"), "Vitara"),
    (re.compile(r"\bNEXA\b"), "Nexa"),
    (re.compile(r"\bVictoris\b", re.I), "Victoris"),
]
JOINED = re.compile(r"(?<=[A-Za-z0-9])-(?=[A-Za-z0-9])")   # 64-colour, 10-digit, ex-showroom
DIGIT_AND = re.compile(r"(\d)\s*(?:आणि|और|and|aur)\s+(?=\d)", re.I)  # "98220 आणि 11223": one number, not two


PHONE_PAIR = re.compile(r"(?<![\d,])([6-9]\d{4})\s*(?:,|and|और|आणि|aur)?\s*(\d{5})(?!\d|,\d)", re.I)  # 98201 45678, 98201 and 45678
PHONE_ONE = re.compile(r"(?<![\d,.])([6-9]\d{9})(?!\d|,\d)")  # 9820145678


def _spell(d: str) -> str:
    return " ".join(d)


HELPLINE = re.compile(r"1800[\s-]?102[\s-]?1800")


def pronounce(text: str) -> str:
    out = HELPLINE.sub("1 8 0 0, 1 0 2, 1 8 0 0", text)  # digits, never "one eight double zero" in a Hindi reply
    out = PHONE_PAIR.sub(lambda m: f"{_spell(m.group(1))}, {_spell(m.group(2))}", out)  # a number is read digit by digit
    out = PHONE_ONE.sub(lambda m: f"{_spell(m.group(1)[:5])}, {_spell(m.group(1)[5:])}", out)
    for rx, repl in NAMES:
        out = rx.sub(repl, out)
    out = DIGIT_AND.sub(r"\1, ", out)
    # a hyphen between a digit and a letter or between words is a space for the voice (not a minus sign)
    out = JOINED.sub(" ", out)
    return out


async def pronounced(stream):
    """Apply pronounce() to a stream of text chunks without cutting a word in half."""
    buf = ""
    async for chunk in stream:
        buf += chunk
        cut = max(buf.rfind(" "), buf.rfind("\n"))
        if cut >= 0:
            yield pronounce(buf[: cut + 1])
            buf = buf[cut + 1:]
    if buf:
        yield pronounce(buf)
