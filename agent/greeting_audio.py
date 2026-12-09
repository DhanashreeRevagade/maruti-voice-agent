"""Riya's greeting as a ready-made recording, so a call does not wait ~1.3 s for it to be voiced.

The recording is made once with the same Sarvam voice the call uses (GitHub Actions workflow
"Greeting audio": python -m agent.greeting_audio make) and stored next to a small JSON note of the
exact text and voice. At call time the recording is used only if that note still matches the
current greeting text and Hindi voice; otherwise Riya falls back to voicing the greeting live, so
an edited greeting can never play stale audio.
"""
from __future__ import annotations

import json
import logging
import wave
from pathlib import Path

log = logging.getLogger("maruti.greeting")
ASSETS = Path(__file__).resolve().parent / "assets"
WAV = ASSETS / "greeting_hi.wav"
NOTE = ASSETS / "greeting_hi.json"
FRAME_MS = 20


def current_voice(opts: dict) -> str:
    """The Hindi voice a live call would use for the greeting ("model/speaker")."""
    v = dict(opts.get("sarvam_tts_voices", {})).get("hi")
    return str(v or f'{opts.get("sarvam_tts_model", "")}/{opts.get("sarvam_tts_speaker", "")}')


def matches(text: str, voice: str) -> bool:
    try:
        note = json.loads(NOTE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return WAV.exists() and note.get("text") == text and note.get("voice") == voice


def load_frames(text: str, voice: str) -> list | None:
    """20 ms audio frames of the stored greeting, or None if missing or out of date."""
    if not matches(text, voice):
        log.info("no matching greeting recording: greeting will be voiced live")
        return None
    from livekit import rtc

    with wave.open(str(WAV), "rb") as w:
        rate, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        pcm = w.readframes(w.getnframes())
    if width != 2:
        return None
    step = rate * FRAME_MS // 1000
    frames = []
    for i in range(0, len(pcm) // (2 * ch), step):
        chunk = pcm[i * 2 * ch:(i + step) * 2 * ch]
        n = len(chunk) // (2 * ch)
        if n:
            frames.append(rtc.AudioFrame(chunk, rate, ch, n))
    return frames or None


async def play(frames: list):
    for f in frames:
        yield f


async def _make() -> None:
    """Voice the greeting with the call's own Sarvam setup and save it (needs SARVAM_API_KEY)."""
    from .language import TTS_CODE
    from .main import CONFIG, GREETING
    from .providers.registry import build_tts
    from livekit.agents.utils import http_context

    http_context._new_session_ctx()  # plugins expect the worker's shared web session
    opts = CONFIG["models"]["options"]
    voice = current_voice(opts)
    tts, _ = build_tts(["sarvam"], opts)
    model, _, speaker = voice.partition("/")
    tts.update_options(target_language_code=TTS_CODE.get("hi", "hi-IN"), model=model, speaker=speaker)
    pcm, rate, ch = bytearray(), None, 1
    async for ev in tts.synthesize(GREETING):
        rate, ch = ev.frame.sample_rate, ev.frame.num_channels
        pcm += bytes(ev.frame.data)
    ASSETS.mkdir(exist_ok=True)
    with wave.open(str(WAV), "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(pcm))
    NOTE.write_text(json.dumps({"text": GREETING, "voice": voice, "sample_rate": rate,
                                "seconds": round(len(pcm) / 2 / ch / rate, 2)}, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8")
    await tts.aclose()
    await http_context._close_http_ctx()
    print(f"saved {WAV.name}: {len(pcm) / 2 / ch / rate:.2f} s at {rate} Hz, voice {voice}")


if __name__ == "__main__":
    import asyncio
    import sys

    if sys.argv[1:] == ["make"]:
        asyncio.run(_make())
    else:
        print("usage: python -m agent.greeting_audio make")
