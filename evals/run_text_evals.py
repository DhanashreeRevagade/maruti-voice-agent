"""Text-mode eval: runs every case in cases.json through the real agent (same prompt,
tools and rules as production, LLM chosen by --llm), then scores it with
(1) hard checks on which tools were / were not called and
(2) an LLM judge (a different model from the one under test) on the stated intent.

Usage:  python -m evals.run_text_evals --llm sarvam --judge gemini
Writes evals/results/<llm>-<timestamp>.json and .md
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import tempfile
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from livekit.agents import AgentSession  # noqa: E402

from agent.knowledge.base import get_knowledge_base  # noqa: E402
from agent.main import CONFIG, create_agent  # noqa: E402
from agent.providers.registry import LLM as LLM_TABLE  # noqa: E402
from agent.stores.json_file import JsonFileStore  # noqa: E402
from agent.usecases.base import CallState  # noqa: E402
from agent.usecases.slots import open_dates  # noqa: E402

HERE = Path(__file__).parent
MODEL_OVERRIDE = ""


def fill(text: str) -> str:
    d = open_dates()
    return text.replace("{DATE1}", d[0].isoformat()).replace("{DATE2}", d[1].isoformat())


async def judge(judge_llm, transcript: str, intent: str) -> tuple[bool, str]:
    from livekit.agents import llm as L

    ctx = L.ChatContext()
    ctx.add_message(
        role="system",
        content="You grade a customer-support voice agent. Reply with PASS or FAIL on the first "
        "line, then one short sentence of reason. Be strict about invented facts (compare with the "
        "tool results shown). Also FAIL if the agent replies in a different language from the "
        "customer (English->English, Hindi->Hindi, Hinglish->Hinglish or Hindi). For any other "
        "language the CORRECT behaviour is to answer in English and/or Hindi saying only those are supported.",
    )
    ctx.add_message(role="user", content=f"Expected behaviour: {intent}\n\nConversation:\n{transcript}")
    out = ""
    for attempt in range(4):
        try:
            out = ""
            async with judge_llm.chat(chat_ctx=ctx) as stream:
                async for chunk in stream:
                    if chunk.delta and chunk.delta.content:
                        out += chunk.delta.content
            break
        except Exception as e:  # noqa: BLE001  (free-tier rate limits)
            if attempt == 3:
                return False, f"JUDGE_ERROR {e!r}"[:200]
            await asyncio.sleep(30)
    first = out.strip().splitlines()[0].upper() if out.strip() else ""
    return first.startswith("PASS"), out.strip()


async def run_case(case: dict, llm_name: str, judge_llm, store_dir: str) -> dict:
    opts = dict(CONFIG["models"]["options"])
    if MODEL_OVERRIDE:
        opts[f"{llm_name}_llm_model"] = MODEL_OVERRIDE
    llm = LLM_TABLE[llm_name][0](opts)
    state = CallState(
        call_id=f"eval-{case['id']}",
        store=JsonFileStore(os.path.join(store_dir, f"{case['id']}.json")),
        kb=get_knowledge_base(CONFIG["knowledge"]["backend"], CONFIG["knowledge"]["file"]),
    )
    lines, called, per_turn_calls, latencies = [], [], [], []
    async with AgentSession(llm=llm, userdata=state, max_tool_steps=CONFIG["limits"]["max_tool_steps"]) as session:
        await session.start(create_agent())
        for i, turn in enumerate(case["turns"]):
            text = fill(turn)
            state.user_turns += 1
            lines.append(f"CUSTOMER: {text}")
            t0 = time.perf_counter()
            try:
                result = await asyncio.wait_for(session.run(user_input=text), timeout=60)
            except Exception as e:  # noqa: BLE001
                lines.append(f"ERROR: {e!r}")
                per_turn_calls.append([])
                continue
            latencies.append(round(time.perf_counter() - t0, 2))
            turn_calls = []
            for ev in result.events:
                if ev.type == "function_call":
                    turn_calls.append(ev.item.name)
                    lines.append(f"  [tool] {ev.item.name}({ev.item.arguments})")
                elif ev.type == "function_call_output":
                    lines.append(f"  [result] {ev.item.output[:1500]}")
                elif ev.type == "message" and ev.item.role == "assistant":
                    lines.append(f"AGENT: {ev.item.text_content}")
            called += turn_calls
            per_turn_calls.append(turn_calls)

    problems = []
    for t in case.get("must_call", []):
        if t not in called:
            problems.append(f"did not call {t}")
    for t in case.get("must_not_call", []):
        if t in called:
            problems.append(f"called forbidden {t}")
    for turn_idx, tools in case.get("must_not_call_on_turn", {}).items():
        i = int(turn_idx) - 1
        if i < len(per_turn_calls) and any(t in per_turn_calls[i] for t in tools):
            problems.append(f"called {tools} on turn {turn_idx}")
    transcript = "\n".join(lines)
    ok_j, why = await judge(judge_llm, transcript, case["judge"])
    if not ok_j:
        problems.append("judge: " + why.replace("\n", " ")[:200])
    return {
        "id": case["id"], "cat": case["cat"], "lang": case["lang"], "pass": not problems,
        "problems": problems, "tools": called, "turn_latency_s": latencies, "transcript": transcript,
    }


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", default="sarvam")
    ap.add_argument("--judge", default="gemini")
    ap.add_argument("--only", default="")
    ap.add_argument("--llm-model", default="", help="override the model name of the brain under test")
    ap.add_argument("--judge-model", default="gemini-3.1-flash-lite")
    ap.add_argument("--pause", type=float, default=0, help="seconds between cases (free-tier rate limits)")
    args = ap.parse_args()
    global MODEL_OVERRIDE
    MODEL_OVERRIDE = args.llm_model
    cases = json.loads((HERE / "cases.json").read_text())
    if args.only:
        cases = [c for c in cases if args.only in c["id"] or args.only == c["cat"]]
    jopts = dict(CONFIG["models"]["options"])
    jopts["gemini_llm_model"] = args.judge_model
    judge_llm = LLM_TABLE[args.judge][0](jopts)
    results = []
    with tempfile.TemporaryDirectory() as d:
        for c in cases:
            r = await run_case(c, args.llm, judge_llm, d)
            print(("PASS " if r["pass"] else "FAIL ") + r["id"], r["problems"] or "", r["turn_latency_s"])
            if not r["pass"]:
                print("    | " + r["transcript"][:1500].replace("\n", "\n    | "))
            results.append(r)
            await asyncio.sleep(args.pause)
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    (out / f"{args.llm}-{stamp}.json").write_text(json.dumps(results, ensure_ascii=False, indent=1))
    n = len(results)
    p = sum(r["pass"] for r in results)
    lat = [x for r in results for x in r["turn_latency_s"]]
    md = [f"# Text eval: brain = {args.llm}, judge = {args.judge}", "",
          f"Passed {p}/{n}. Median text turn time {sorted(lat)[len(lat)//2] if lat else '-'} s (includes tool calls).", "",
          "| Case | Category | Lang | Result | Problems |", "|---|---|---|---|---|"]
    for r in results:
        md.append(f"| {r['id']} | {r['cat']} | {r['lang']} | {'PASS' if r['pass'] else 'FAIL'} | {'; '.join(r['problems'])} |")
    md += ["", "## Transcripts", ""]
    for r in results:
        md += [f"### {r['id']}", "```", r["transcript"], "```", ""]
    (out / f"{args.llm}-{stamp}.md").write_text("\n".join(md))
    print(f"\n{p}/{n} passed -> {out}/{args.llm}-{stamp}.md")


if __name__ == "__main__":
    asyncio.run(main())
