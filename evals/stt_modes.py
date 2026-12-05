"""Small experiment: the same Hinglish / Hindi / Marathi lines through Sarvam speech-to-text in
different output modes, scored on whether the words that matter (car, time, place, digits) survive.

Audio is generated with Sarvam Bulbul (clean synthetic speech), so this measures how each MODE
writes the words down, not real-world noise or accents. Usage: python -m evals.stt_modes
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from pathlib import Path

import aiohttp
from dotenv import load_dotenv
from livekit.plugins import sarvam

load_dotenv()

# (spoken text, TTS language, keyword groups: each group passes if ANY variant appears)
LINES = [
    ("मुझे Brezza का test drive चाहिए", "hi-IN", [["brezza", "ब्रेज़ा", "ब्रेजा", "ब्रेझा"], ["test drive", "टेस्ट ड्राइव"]]),
    ("Booking ग्यारह बजे की कर दो, actually नहीं, साढ़े ग्यारह", "hi-IN", [["11:30", "साढ़े ग्यारह", "sadhe gyarah", "saadhe gyaarah", "साढ़े 11"]]),
    ("मेरी गाड़ी का AC cooling नहीं कर रहा", "hi-IN", [["ac", "एसी"], ["cooling", "कूलिंग"]]),
    ("Pune में Baner के पास service centre है क्या?", "hi-IN", [["pune", "पुणे"], ["baner", "बाणेर", "बानेर"], ["service", "सर्विस"]]),
    ("मेरा नंबर है 98765 43210", "hi-IN", [["9876543210", "98765 43210", "98765-43210"]]),
    ("Can I get a service appointment कल morning?", "hi-IN", [["service", "सर्विस"], ["appointment", "अपॉइंटमेंट"], ["morning", "मॉर्निंग"], ["कल", "kal"]]),
    ("मला service appointment पाहिजे", "mr-IN", [["service", "सर्विस"], ["appointment", "अपॉइंटमेंट"], ["पाहिजे", "pahije"]]),
    ("मेरी Swift का नंबर MH12 AB 1234 है", "hi-IN", [["swift", "स्विफ्ट"], ["mh12", "mh 12", "एमएच"], ["1234"]]),
]
CONFIGS = [("saaras:v3", "transcribe"), ("saaras:v3", "codemix"), ("saaras:v3", "translit"), ("saaras:v3", "verbatim"), ("saaras:v4", "codemix")]


def norm(s: str) -> str:
    s = s.lower().replace("-", " ")
    return re.sub(r"(?<=\d)[ ,](?=\d)", "", s)  # "98765 43210" -> "9876543210"


def score(text: str, groups) -> float:
    t = norm(text)
    return sum(any(norm(v) in t for v in g) for g in groups) / len(groups)


async def main() -> None:
    out, rows = [], []
    async with aiohttp.ClientSession() as http:
        audio = []
        for text, lang, _ in LINES:
            tts = sarvam.TTS(target_language_code=lang, model="bulbul:v3", speaker="priya", http_session=http)
            audio.append(await tts.synthesize(text).collect())
        for model, mode in CONFIGS:
            total = 0.0
            for (text, lang, groups), frame in zip(LINES, audio):
                stt = sarvam.STT(language="unknown", model=model, mode=mode, http_session=http)
                try:
                    ev = await stt.recognize(buffer=frame)
                    heard = ev.alternatives[0].text if ev.alternatives else ""
                except Exception as e:  # noqa: BLE001
                    heard = f"ERROR {e!r}"[:120]
                sc = score(heard, groups)
                total += sc
                rows.append({"model": model, "mode": mode, "said": text, "heard": heard, "score": sc})
                print(f"{model} {mode:10s} {sc:.2f} | {text} -> {heard}")
            out.append((model, mode, total / len(LINES)))
    md = ["# Sarvam STT modes on Hinglish / Hindi / Marathi lines", "",
          "Synthetic audio (Bulbul v3), so this compares how each mode writes words down, not noise robustness.", "",
          "| Model | Mode | Key-word accuracy |", "|---|---|---|"]
    md += [f"| {m} | {mo} | {round(100 * s)}% |" for m, mo, s in out]
    md += ["", "| Model | Mode | Said | Heard | Score |", "|---|---|---|---|---|"]
    md += [f"| {r['model']} | {r['mode']} | {r['said']} | {r['heard'].replace('|', '/')} | {r['score']:.2f} |" for r in rows]
    res = Path(__file__).parent / "results"
    res.mkdir(exist_ok=True)
    (res / "stt_modes.md").write_text("\n".join(md))
    (res / "stt_modes.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    print("\n".join(md[:12]))


if __name__ == "__main__":
    asyncio.run(main())
