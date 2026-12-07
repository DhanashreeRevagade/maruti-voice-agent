"""Model providers, by name.

Each provider is a tiny factory function. To add a new vendor (say ElevenLabs
TTS), write one function below, add it to the matching dict, and put its name
in config.toml. Nothing else in the agent changes.

A provider whose API key is missing is skipped with a warning, so the chain
still works with whatever keys exist.
"""

from __future__ import annotations

import logging
import os
from typing import Callable

from livekit.agents import llm, stt, tts

log = logging.getLogger("maruti.providers")


# ---------- speech to text ----------
def _sarvam_stt(o: dict) -> stt.STT:
    from livekit.plugins import sarvam

    model = o.get("sarvam_stt_model", "saaras:v4")
    return sarvam.STTStreaming(
        language="auto",
        model=model,
        mode=o.get("sarvam_stt_mode", "codemix"),
        # "fast" latency profile: finals arrive sooner after the caller stops speaking
        stream_type=o.get("sarvam_stt_stream_type", "balanced"),
        # silence the speech service waits for before it finalises a turn (its default was ~1.4 s of
        # delay after the caller stopped; measured in live calls). Lower = faster replies.
        vad_min_silence_ms=int(o["sarvam_stt_silence_ms"]) if o.get("sarvam_stt_silence_ms") else None,
        # key terms bias recognition toward car and place names (saaras:v4 only)
        keyterms=list(o.get("sarvam_stt_keyterms", [])) if model == "saaras:v4" else None,
    )


def _deepgram_stt(o: dict) -> stt.STT:
    from livekit.plugins import deepgram

    # "multi" = Deepgram's code-switching mode (Hindi + English in one sentence)
    return deepgram.STT(model=o.get("deepgram_stt_model", "nova-3"), language="multi")


# ---------- the brain ----------
def _sarvam_llm(o: dict) -> llm.LLM:
    from livekit.plugins import sarvam

    return sarvam.LLM(model=o.get("sarvam_llm_model", "sarvam-105b-conversations"), temperature=0.3)


def _gemini_llm(o: dict) -> llm.LLM:
    from livekit.plugins import google

    return google.LLM(model=o.get("gemini_llm_model", "gemini-3.5-flash-lite"), temperature=0.3)


# ---------- text to speech ----------
def _sarvam_tts(o: dict) -> tts.TTS:
    from livekit.plugins import sarvam

    # hi-IN voices read Devanagari Hindi, Hinglish and English naturally
    return sarvam.TTS(
        target_language_code="hi-IN",
        model=o.get("sarvam_tts_model", "bulbul:v3"),
        speaker=o.get("sarvam_tts_speaker", "priya"),
    )


def _gemini_tts(o: dict) -> tts.TTS:
    from livekit.plugins.google.beta import GeminiTTS

    return GeminiTTS(
        instructions="Speak as a warm, polite Indian customer-care agent. Natural pace."
    )


STT: dict[str, tuple[Callable[[dict], stt.STT], str]] = {
    "sarvam": (_sarvam_stt, "SARVAM_API_KEY"),
    "deepgram": (_deepgram_stt, "DEEPGRAM_API_KEY"),
}
LLM: dict[str, tuple[Callable[[dict], llm.LLM], str]] = {
    "sarvam": (_sarvam_llm, "SARVAM_API_KEY"),
    "gemini": (_gemini_llm, "GOOGLE_API_KEY"),
}
TTS: dict[str, tuple[Callable[[dict], tts.TTS], str]] = {
    "sarvam": (_sarvam_tts, "SARVAM_API_KEY"),
    "gemini": (_gemini_tts, "GOOGLE_API_KEY"),
}


def _build(kind: str, table: dict, names: list[str], opts: dict) -> list:
    out = []
    for name in names:
        if name not in table:
            raise ValueError(f"Unknown {kind} provider '{name}'. Known: {list(table)}")
        factory, env_key = table[name]
        if not os.environ.get(env_key):
            log.warning("skipping %s provider %s: %s not set", kind, name, env_key)
            continue
        out.append((name, factory(opts)))
    if not out:
        raise RuntimeError(f"No usable {kind} provider. Set an API key for one of {names}.")
    return out


def build_stt(names, opts, vad):
    items = _build("stt", STT, names, opts)
    if len(items) == 1:
        return items[0][1], [n for n, _ in items]
    # Non-streaming fallbacks need a VAD; ours are streaming but pass it anyway.
    return stt.FallbackAdapter([i for _, i in items], vad=vad), [n for n, _ in items]


def build_llm(names, opts):
    items = _build("llm", LLM, names, opts)
    if len(items) == 1:
        return items[0][1], [n for n, _ in items]
    # sticky=True: once Sarvam fails (e.g. credit exhausted) stay on the backup
    return (
        llm.FallbackAdapter([i for _, i in items], attempt_timeout=6.0, sticky=True),
        [n for n, _ in items],
    )


def build_tts(names, opts):
    items = _build("tts", TTS, names, opts)
    if len(items) == 1:
        return items[0][1], [n for n, _ in items]
    return tts.FallbackAdapter([i for _, i in items], max_retry_per_tts=1), [n for n, _ in items]
