"""Print the newest calls from the public (masked) /api/data feed with a self-talk check.

Self-talk = a "caller" turn that is mostly Riya's own words (her speakers heard by the caller's microphone) or
two agent replies in a row with no new caller text. Used from the "Recent calls" Actions workflow, because the
agent's own container cannot reach the live site.
"""
import json
import re
import sys
import urllib.request


def words(t):
    return [w for w in re.findall(r"[\wऀ-ॿ]+", (t or "").lower()) if len(w) > 1]


def overlap(user, agent):
    u, a = words(user), set(words(agent))
    return sum(w in a for w in u) / len(u) if len(u) >= 3 else 0.0


def main(src, n):
    raw = urllib.request.urlopen(src, timeout=60).read() if src.startswith("http") else open(src, "rb").read()
    calls = json.loads(raw)["calls"][-n:]
    for c in calls:
        print("=" * 90)
        print("CALL", c.get("call"), "ended", c.get("ended_at"), "dur", c.get("duration_s"), "s", c.get("models"))
        prev_agent, prev_role, flags = "", "", 0
        for i, t in enumerate(c["turns"]):
            role, text = t.get("role", "?"), (t.get("text") or "")
            if role in ("user", "caller", "customer"):
                ov = overlap(text, prev_agent)
                mark = "  <== ECHO? %.0f%% of these words were just said by Riya" % (100 * ov) if ov >= 0.5 else ""
                flags += bool(mark)
                print(f"[{i}] USER  {text[:160]}{mark}")
            elif role in ("agent", "assistant", "riya"):
                mark = "  <== AGENT TWICE" if prev_role in ("agent", "assistant", "riya") else ""
                flags += bool(mark)
                print(f"[{i}] RIYA  {text[:160]}{mark}")
                prev_agent = text
            else:
                print(f"[{i}] {role.upper():6}", json.dumps({k: v for k, v in t.items() if k != 'role'}, ensure_ascii=False)[:140])
            prev_role = role
        print("self-talk flags:", flags)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8)
