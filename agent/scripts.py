"""Speech-recognition script slips.

The speech service sometimes labels a Hindi or Marathi caller as Punjabi, Gujarati, Bengali, Kannada ...
and writes the words in that script. Indian scripts share one letter layout (Unicode keeps the same
order inside each 128-letter block), so shifting the code points gives Devanagari that Riya can read as
Hindi or Marathi. Riya then answers in the caller's current language and never says "please speak in
one of three languages" to someone who did.
"""

from __future__ import annotations

# block start of each Indic script; Devanagari is U+0900
BLOCKS = {"bengali": 0x0980, "gurmukhi": 0x0A00, "gujarati": 0x0A80, "oriya": 0x0B00, "tamil": 0x0B80,
          "telugu": 0x0C00, "kannada": 0x0C80, "malayalam": 0x0D00}


def _block(c: str) -> int | None:
    o = ord(c)
    for start in BLOCKS.values():
        if start <= o < start + 0x80:
            return start
    return None


def to_devanagari(text: str) -> str:
    return "".join(chr(ord(c) - start + 0x0900) if (start := _block(c)) else c for c in text)


def wrong_script(text: str) -> bool:
    """True when the letters are mostly in another Indian script (not Devanagari or Latin)."""
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(1 for c in letters if _block(c)) / len(letters) > 0.3
