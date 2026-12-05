"""Streaming check (the path live calls use): the same lines as stt_modes.py, streamed in real time
through Sarvam's realtime STT, comparing saaras:v3-realtime (current) with saaras:v4, codemix mode,
with and without key terms. Reports key-word accuracy and time from end of speech to final text."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path

import aiohttp
from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import stt as lstt
from livekit.plugins import sarvam

from evals.stt_modes import LINES, score

load_dotenv()
KEYTERMS = ["Brezza", "Swift", "Baleno", "Dzire", "Ertiga", "Fronx", "Grand Vitara", "Wagon R", "Pune", "Baner"]
CONFIGS = [("saaras:v3-realtime", None), ("saaras:v4", None), ("saaras:v4", KEYTERMS)]


async def run_one(stt, frame: rtc.AudioFrame) -> tuple[str, float]:
    stream = stt.stream()
    finals, t_end = [], 0.0

    async def reader():
        async for ev in stream:
            if ev.type == lstt.SpeechEventType.FINAL_TRANSCRIPT and ev.alternatives:
                finals.append((time.perf_counter(), ev.alternatives[0].text))

    task = asyncio.create_task(reader())
    sr, step = frame.sample_rate, frame.sample_rate // 50  # 20 ms chunks, real time
    data = frame.data
    for i in range(0, len(data), step):
        chunk = data[i:i + step]
        stream.push_frame(rtc.AudioFrame(chunk.tobytes(), sr, 1, len(chunk)))
        await asyncio.sleep(0.02)
    t_end = time.perf_counter()
    silence = rtc.AudioFrame(bytes(step * 2), sr, 1, step)
    for _ in range(100):  # 2 s of silence so endpointing fires
        stream.push_frame(silence)
        await asyncio.sleep(0.02)
    stream.end_input()
    try:
        await asyncio.wait_for(task, 8)
    except asyncio.TimeoutError:
        task.cancel()
    text = " ".join(t for _, t in finals)
    lag = (finals[0][0] - t_end) if finals else -1
    return text, lag


async def main() -> None:
    md = ["# Sarvam streaming STT: v3-realtime vs v4 (codemix)", "",
          "| Model | Key terms | Key-word accuracy | Median end-of-speech to final text (s) |", "|---|---|---|---|"]
    detail = ["", "| Model | Key terms | Said | Heard | Score | Lag s |", "|---|---|---|---|---|---|"]
    async with aiohttp.ClientSession() as http:
        audio = []
        for text, lang, _ in LINES:
            tts = sarvam.TTS(target_language_code=lang, model="bulbul:v3", speaker="priya", http_session=http)
            audio.append(await tts.synthesize(text).collect())
        for model, kt in CONFIGS:
            scores, lags = [], []
            for (text, lang, groups), frame in zip(LINES, audio):
                try:
                    stt = sarvam.STTStreaming(language="auto", model=model,
                                              mode="codemix", keyterms=kt, http_session=http)
                    heard, lag = await run_one(stt, frame)
                except Exception as e:  # noqa: BLE001
                    heard, lag = f"ERROR {e!r}"[:150], -1
                sc = score(heard, groups)
                scores.append(sc)
                if lag >= 0:
                    lags.append(lag)
                print(f"{model} kt={bool(kt)} {sc:.2f} {lag:.2f}s | {text} -> {heard}")
                detail.append(f"| {model} | {'yes' if kt else 'no'} | {text} | {heard.replace('|', '/')} | {sc:.2f} | {lag:.2f} |")
            med = sorted(lags)[len(lags) // 2] if lags else -1
            md.append(f"| {model} | {'yes' if kt else 'no'} | {round(100 * sum(scores) / len(scores))}% | {med:.2f} |")
    res = Path(__file__).parent / "results"
    res.mkdir(exist_ok=True)
    (res / "stt_stream.md").write_text("\n".join(md + detail))
    print("\n".join(md))


if __name__ == "__main__":
    asyncio.run(main())
