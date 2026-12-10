"""Check that every count of tests quoted in the docs matches the repository.

    python -m scripts.doc_counts          # print the real counts and check README, docs/ and web/
    python -m scripts.doc_counts --fix    # also rewrite web/kb/evidence.json from the eval files

The numbers come from the files themselves, so they are the source of truth:
- main cases       = entries in evals/cases.json
- gate cases       = entries in evals/cases.json with "regression": true (the deploy gate runs exactly these)
- catalogue cases  = entries in evals/catalogue.json
- unit tests       = tests pytest collects from tests/ (skipped if pytest is not installed)
- knowledge entries = what the agent searches on a call (agent/knowledge, model data included)

The docs must use one of the phrasings in PATTERNS when they state a count. Dated history
(docs/CHANGELOG.md, "40/50 on 5 Dec") is not checked: a past result stays true.
Runs in CI on every pull request (.github/workflows/docs-check.yml).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKED = ["README.md", *sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "docs").glob("*.md")
                                if p.name != "CHANGELOG.md"), "web/admin.html", "scripts/export_evidence.py"]

PATTERNS = {  # count name -> phrasings a doc may use; the first group is the number
    "main": [r"(\d+) main (?:cases|evaluation cases|text cases)", r"main suite is `evals/cases\.json` \((\d+) cases",
             r"out of (\d+) in the main suite", r"Main text-eval set \((\d+) cases\)", r"all (\d+) main cases"],
    "gate": [r"(\d+) gate every deploy", r"(\d+) (?:cases )?(?:are tagged|flagged) `regression`",
             r"(\d+) regression cases", r"\((\d+) flagged `regression`\)", r"those (\d+) against the real models"],
    "catalogue": [r"(\d+)-case (?:use-case )?catalogue", r"Use-case catalogue \((\d+) cases\)"],
    "unit": [r"(\d+) unit tests", r"Unit tests \((\d+)\)", r"unit tests of the hard rules \((\d+)"],
    "kb": [r"(\d+) knowledge entries"],
}


def counts(with_unit: bool = True) -> dict:
    main = json.loads((ROOT / "evals" / "cases.json").read_text(encoding="utf-8"))
    cat = json.loads((ROOT / "evals" / "catalogue.json").read_text(encoding="utf-8"))
    out = {"main": len(main), "gate": sum(1 for c in main if c.get("regression")), "catalogue": len(cat),
           "catalogue_original": sum(1 for c in cat if not c["id"].upper().startswith("FB")), "unit": None, "kb": None}
    try:  # what the agent actually searches: the FAQ file plus entries built from the model data
        from agent.knowledge.base import KeywordKB
        out["kb"] = len(KeywordKB(ROOT / "agent" / "knowledge" / "maruti_faq.md").entries)
    except Exception:
        pass
    if with_unit:
        try:
            r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "tests"], cwd=ROOT,
                               capture_output=True, text=True, timeout=300)
            m = re.search(r"(\d+) tests? collected", r.stdout)
            out["unit"] = int(m.group(1)) if m else None
        except Exception:  # pytest missing: the unit count is not checked
            out["unit"] = None
    return out


def check(real: dict) -> list[str]:
    problems = []
    for rel in CHECKED:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for name, pats in PATTERNS.items():
            if real.get(name) is None:
                continue
            for pat in pats:
                for m in re.finditer(pat, text):
                    if int(m.group(1)) != real[name]:
                        line = text.count("\n", 0, m.start()) + 1
                        problems.append(f"{rel}:{line}: says {m.group(0)!r}, the repository has {real[name]} ({name})")
    from scripts.export_evidence import OUT, suites
    if json.loads(OUT.read_text(encoding="utf-8"))["suites"] != json.loads(json.dumps(suites())):
        problems.append("web/kb/evidence.json is out of date: run python -m scripts.export_evidence")
    return problems


def main() -> None:
    real = counts()
    print("Real counts:", json.dumps(real))
    if "--fix" in sys.argv:
        subprocess.run([sys.executable, "-m", "scripts.export_evidence"], cwd=ROOT, check=True)
    problems = check(real)
    for p in problems:
        print("MISMATCH", p)
    if problems:
        raise SystemExit(1)
    print("All counts in the docs match the repository.")


if __name__ == "__main__":
    main()
