"""Turn a real call transcript into DRAFT eval cases, one per flagged reply.

Input: the "Transcript JSON" cell of one row in the "Call transcripts" tab of the bookings sheet,
saved to a file (or the whole transcript record). Output: evals/drafts/<call_id>.json.

A person then opens the draft, writes what Riya SHOULD have done in "judge", adds hard checks
(must_call, must_not_call, expect_booked ...) and moves it into cases.json with "regression": true.
From then on it runs before every deploy. Nothing is ever added to the agent automatically.

    python -m evals.calls_to_cases path/to/transcript.json [--all]

--all makes a draft from the whole call even without flags (useful for a call that went wrong
without anyone tapping Flag).
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

HERE = Path(__file__).parent


def _lang(text: str) -> str:
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    return "en"


def drafts_from_turns(turns: list[dict], call_id: str, whole_call: bool = False) -> list[dict]:
    out = []
    users: list[str] = []
    last_agent = ""
    n = 0
    for t in turns:
        role = t.get("role")
        if role == "user" and t.get("text"):
            users.append(t["text"])
        elif role == "assistant":
            last_agent = t.get("text", "")
        elif role == "flag" and users:
            n += 1
            out.append({
                "id": f"call-{call_id[-6:]}-flag{n}",
                "cat": "from-call",
                "lang": _lang(users[-1]),
                "turns": list(users),
                "draft": True,
                "flagged_reply": t.get("text") or last_agent,
                "tester_note": t.get("note", ""),
                "judge": "TODO: describe what Riya should have said or done at the last turn.",
            })
    if whole_call and users and not out:
        out.append({
            "id": f"call-{call_id[-6:]}-full", "cat": "from-call", "lang": _lang(users[0]),
            "turns": users, "draft": True,
            "judge": "TODO: describe the correct outcome of this call.",
        })
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    data = json.loads(Path(a.path).read_text(encoding="utf-8"))
    turns = data["turns"] if isinstance(data, dict) else data
    call_id = data.get("call_id", Path(a.path).stem) if isinstance(data, dict) else Path(a.path).stem
    drafts = drafts_from_turns(turns, call_id, a.all)
    out = HERE / "drafts" / f"{call_id}.json"
    out.write_text(json.dumps(drafts, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(drafts)} draft case(s) -> {out}")


if __name__ == "__main__":
    main()
