"""Experiment: which voice sounds best for Riya's ENGLISH replies.

Every candidate voice reads the same three English lines Riya really says. For each voice we
record: time to the first audio (what the caller waits for), whether Sarvam speech-to-text
(saaras:v4) hears the key words back correctly (a rough clarity check), and the audio itself,
saved as MP3 under web/voices/ with a small listening page, so a person can judge smoothness
by ear. Usage: python -m evals.tts_voices
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import time
import wave
from pathlib import Path

import aiohttp
from dotenv import load_dotenv
from livekit.plugins import sarvam

load_dotenv()

LINES = [
    ("Hello, I'm Riya from Maruti Suzuki. How can I help you today?",
     ["riya", "maruti suzuki", "help"]),
    ("Your Brezza test drive at our Baner showroom in Pune is confirmed for Monday at eleven thirty in the morning. "
     "The details are sent to your mobile by SMS.",
     ["brezza", "test drive", "baner", "pune", "monday", "sms"]),
    ("Is there anything else I can help you with?", ["anything else", "help"]),
]

# (id shown on the page, provider, model, speaker, language code, note)
SARVAM = [
    ("current-v3-priya", "sarvam", "bulbul:v3", "priya", "en-IN", "Current voice (Bulbul v3, priya)"),
    ("v3-ishita", "sarvam", "bulbul:v3", "ishita", "en-IN", "Bulbul v3, ishita (Sarvam's recommended English female)"),
    ("v4-simran-customer", "sarvam", "bulbul:v4-flash", "simran_en_customer", "en-IN", "Bulbul v4 Flash, Simran, customer care"),
    ("v4-ishita-customer", "sarvam", "bulbul:v4-flash", "ishita_en_customer", "en-IN", "Bulbul v4 Flash, Ishita, customer care"),
    ("v4-neha-customer", "sarvam", "bulbul:v4-flash", "neha_en_customer", "en-IN", "Bulbul v4 Flash, Neha, customer care"),
    ("v4-shalini-customer", "sarvam", "bulbul:v4-flash", "shalini_en_customer", "en-IN", "Bulbul v4 Flash, Shalini, customer care"),
    ("v4-simran-automobile", "sarvam", "bulbul:v4-flash", "simran_en_automobile", "en-IN", "Bulbul v4 Flash, Simran, automobile"),
    ("v4-simran-conversation", "sarvam", "bulbul:v4-flash", "simran_en_conversation", "en-IN", "Bulbul v4 Flash, Simran, conversational"),
]
GEMINI = [("gemini-kore", "gemini", "gemini-3.1-flash-tts-preview", "Kore", "en", "Gemini TTS, Kore (backup voice, free tier)")]

OUT = Path(__file__).resolve().parent.parent / "web" / "voices"


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", " ", s.lower())


def save_wav(path: Path, frames) -> None:
    data = b"".join(bytes(f.data) for f in frames)
    f0 = frames[0]
    with wave.open(str(path), "wb") as w:
        w.setnchannels(f0.num_channels)
        w.setsampwidth(2)
        w.setframerate(f0.sample_rate)
        w.writeframes(data)


def to_mp3(wav: Path) -> Path:
    mp3 = wav.with_suffix(".mp3")
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-b:a", "64k", str(mp3)], check=True)
        wav.unlink()
        return mp3
    return wav


def build(provider, model, speaker, lang, http):
    if provider == "sarvam":
        return sarvam.TTS(target_language_code=lang, model=model, speaker=speaker, http_session=http)
    from livekit.plugins.google.beta import GeminiTTS

    return GeminiTTS(model=model, voice_name=speaker,
                     instructions="Speak as a warm, polite Indian customer-care agent. Natural pace.")


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    voices = list(SARVAM) + (GEMINI if os.environ.get("GOOGLE_API_KEY") else [])
    rows = []
    async with aiohttp.ClientSession() as http:
        for vid, provider, model, speaker, lang, note in voices:
            firsts, frames_all, err = [], [], ""
            try:
                tts = build(provider, model, speaker, lang, http)
                for text, _ in LINES:
                    t0 = time.perf_counter()
                    first = None
                    frames = []
                    async for ev in tts.synthesize(text):
                        if first is None:
                            first = time.perf_counter() - t0
                        frames.append(ev.frame)
                    firsts.append(first or 0.0)
                    frames_all.append(frames)
            except Exception as e:  # noqa: BLE001
                err = f"{type(e).__name__}: {e}"[:200]
            if err or not frames_all:
                rows.append({"id": vid, "note": note, "error": err})
                print(f"{vid}: ERROR {err}")
                continue
            # one file per voice: the three lines back to back
            allf = [f for fr in frames_all for f in fr]
            save_wav(OUT / f"{vid}.wav", allf)
            path = to_mp3(OUT / f"{vid}.wav")
            # clarity check: Sarvam STT hears each line back
            heard_score, heard = 0.0, []
            for (text, keys), fr in zip(LINES, frames_all):
                try:
                    from livekit import rtc

                    buf = rtc.combine_audio_frames(fr)
                    stt = sarvam.STT(language="en-IN", model="saaras:v4", mode="transcribe", http_session=http)
                    ev = await stt.recognize(buffer=buf)
                    h = ev.alternatives[0].text if ev.alternatives else ""
                except Exception as e:  # noqa: BLE001
                    h = f"ERROR {e!r}"[:100]
                heard.append(h)
                heard_score += sum(k in norm(h) for k in keys) / len(keys)
            rows.append({"id": vid, "note": note, "model": model, "speaker": speaker, "file": path.name,
                         "first_audio_s": round(sum(firsts) / len(firsts), 2),
                         "clarity": round(100 * heard_score / len(LINES)), "heard": heard})
            print(f"{vid}: first audio {rows[-1]['first_audio_s']} s, clarity {rows[-1]['clarity']}%")

    (OUT / "results.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    cards = []
    for r in rows:
        if r.get("error"):
            cards.append(f"<div class=c><b>{r['note']}</b><p class=err>Could not generate: {r['error']}</p></div>")
            continue
        cards.append(
            f"<div class=c><b>{r['note']}</b><p>Starts speaking after {r['first_audio_s']} s on average. "
            f"Key words heard back correctly: {r['clarity']}%.</p>"
            f"<audio controls preload=none src='{r['file']}'></audio><p class=id>Voice id: {r['speaker']}</p></div>")
    html = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            "<title>Riya English voice samples</title><style>body{font-family:system-ui;max-width:760px;margin:24px auto;"
            "padding:0 16px;color:#1d2433}.c{border:1px solid #e2e6ee;border-radius:10px;padding:12px 14px;margin:10px 0}"
            "audio{width:100%}.id{color:#6b7488;font-size:13px}.err{color:#b42318}</style>"
            "<h1>Riya - English voice samples</h1><p>Each sample reads the same three English lines Riya says on a call. "
            "Listen with headphones and pick the one that sounds smoothest.</p>" + "".join(cards))
    (OUT / "index.html").write_text(html)
    print(json.dumps(rows, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
