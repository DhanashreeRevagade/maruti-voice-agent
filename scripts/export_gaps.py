"""Write docs/MODEL_GAPS.md: which facts each model still lacks, from web/kb/cars.json.

Run after python -m scripts.export_cars:  python -m scripts.export_gaps
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build() -> str:
    d = json.loads((ROOT / "web" / "kb" / "cars.json").read_text(encoding="utf-8"))
    total = sum(len(c["missing"]) for c in d["cars"])
    lines = [
        "# Model data gaps",
        "",
        f"Generated from `web/kb/cars.json` (checked {d['checked']}). A gap means no Maruti page, brochure or press release",
        "states the fact, so Riya says it is not stated and the dealer will confirm; she never answers \"no\".",
        f"{total} gaps across {len(d['cars'])} models. The same table is on the /admin page (Coverage).",
        "",
        "| Model | Network | Gaps | Trim features from a review site |",
        "|---|---|---|---|",
    ]
    for c in d["cars"]:
        trims = c["trims"]["site"] if c.get("trims") else "no"
        lines.append(f"| {c['model']} | {c['network']} | {', '.join(c['missing']) or 'none'} | {trims} |")
    lines += ["", "To close a gap, send the figure with its official source (page or brochure) and it goes into the model facts file.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    (ROOT / "docs" / "MODEL_GAPS.md").write_text(build(), encoding="utf-8")
    print("wrote docs/MODEL_GAPS.md")
