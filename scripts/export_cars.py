"""Write web/kb/cars.json: every car fact Riya can use, for the /data and /admin pages.

Run after changing agent/knowledge/*.py:  python -m scripts.export_cars
A test checks the file is up to date, so the pages never show stale facts.
"""

from __future__ import annotations

import json
from pathlib import Path

from agent.knowledge import model_details as D
from agent.knowledge import model_facts as F
from agent.knowledge import trims as T
from agent.knowledge import variants as V

OUT = Path(__file__).resolve().parent.parent / "web" / "kb" / "cars.json"


def build() -> dict:
    cars = []
    for m, f in F.MODELS.items():
        d = D.DETAILS.get(m, {})
        facts = [[label, f.get(k) or ""] for k, label in F.FIELDS]
        facts += [["Price range", d.get("price_range") or ""], ["Engine", d.get("engine") or ""],
                  ["Highlights", ", ".join(d.get("highlights") or [])], ["Interior", ", ".join(d.get("interior") or [])],
                  ["Safety and driving aids", ", ".join(d.get("safety") or [])], ["Colour names", d.get("colours") or ""]]
        t = T.TRIMS.get(m)
        cars.append({
            "model": m, "network": f["network"], "sources": F.sources(m).split("; "),
            "facts": facts, "missing": [lab for lab, v in facts if not v],
            "conflicts": f.get("conflicts") or ([D.CONFLICTS[m]] if m in D.CONFLICTS else []),
            "variants": [list(r) for r in V.table(m)], "variant_note": V.NOTES.get(m, ""),
            "trims": ({"site": t["site"], "date": t["date"], "url": t["url"], "rows": T.rows(m)} if t else None),
        })
    return {"checked": F.VERIFIED, "fields": [lab for _, lab in F.FIELDS], "cars": cars}


def text() -> str:
    return json.dumps(build(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text(), encoding="utf-8")
    print("wrote", OUT)
