"""Regression tests for the slow wake-up reported 9 Dec 2026 ("Riya takes 40+ s to join").

Causes found: (1) LiveKit's free plan puts the server to sleep and the wake-up room closed after
20 s, before a 30+ s cold start finished; (2) every call spent ~2 s loading provider libraries
before the greeting; (3) the greeting was voiced live on every call (~1.3 s).
"""
import asyncio
import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent


def test_wake_room_outlives_a_cold_start():
    js = (ROOT / "web/api/token.js").read_text()
    secs = int(re.search(r"WARM_ROOM_SECONDS\s*=\s*(\d+)", js).group(1))
    assert secs >= 120, "the wake-up room must stay open longer than a cold start (30+ s measured)"
    assert "emptyTimeout: WARM_ROOM_SECONDS" in js


def test_keep_awake_schedule_runs_every_5_minutes_and_never_joins():
    wf = (ROOT / ".github/workflows/keep-awake.yml").read_text()
    assert "cron: '2-59/5 * * * *'" in wf
    assert '"warm-' in wf, "keep-awake rooms must be warm- rooms, which the agent never joins"


def test_prewarm_loads_call_libraries_before_the_call(monkeypatch):
    from agent import main

    for key in ("SARVAM_API_KEY", "GOOGLE_API_KEY", "DEEPGRAM_API_KEY"):  # objects are built, never called
        monkeypatch.setenv(key, __import__("os").environ.get(key) or "test")
    proc = SimpleNamespace(userdata={})
    main.prewarm(proc)
    assert "livekit.plugins.sarvam" in sys.modules
    assert "livekit.plugins.noise_cancellation" in sys.modules
    m = main.CONFIG["models"]
    t = time.time()
    main.build_stt(m["stt"], m["options"], proc.userdata["vad"])
    main.build_llm(m["llm"], m["options"])
    main.build_tts(m["tts"], m["options"])
    main.create_agent()
    assert time.time() - t < 0.5, "call set-up must be done in prewarm, not when the call arrives"


def test_greeting_recording_matches_current_greeting_and_voice():
    from agent import greeting_audio
    from agent.main import CONFIG, GREETING

    voice = greeting_audio.current_voice(CONFIG["models"]["options"])
    assert greeting_audio.matches(GREETING, voice), (
        "greeting text or Hindi voice changed: run the 'Greeting audio' workflow to re-record it")
    frames = greeting_audio.load_frames(GREETING, voice)
    assert frames and sum(f.samples_per_channel for f in frames) / frames[0].sample_rate > 1.0


def test_stale_greeting_recording_is_never_played():
    from agent import greeting_audio

    assert greeting_audio.load_frames("a different greeting", "bulbul:v4-flash/simran_enhi_customer") is None


class _FakeCtx:
    def __init__(self, room):
        self.job = SimpleNamespace(room=SimpleNamespace(name=room))
        self.room = SimpleNamespace(name=room)
        self.connected = False
        self.marked = None
        self.ended = None

        async def update_room_metadata(req):
            self.marked = req

        self.api = SimpleNamespace(room=SimpleNamespace(update_room_metadata=update_room_metadata))

    async def connect(self, *a, **k):
        self.connected = True

    def shutdown(self, reason=""):
        self.ended = reason


def test_wake_up_job_marks_room_without_joining():
    from agent import main

    ctx = _FakeCtx("warm-ka-abcdef")
    asyncio.run(main.entrypoint(ctx))
    assert not ctx.connected, "joining a wake-up room would use the free plan's agent minutes"
    assert ctx.marked is not None and ctx.marked.room == "warm-ka-abcdef" and "awake_at" in ctx.marked.metadata
    assert ctx.ended == "warm-up"
