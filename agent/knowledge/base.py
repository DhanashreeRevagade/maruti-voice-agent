"""Knowledge base contract plus the default keyword-search implementation.

Swap to embeddings / a vector DB by writing one class with `search()` and
registering it in get_knowledge_base(). The FAQ tool only calls search().
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass
class Entry:
    question: str
    answer: str


class KnowledgeBase(Protocol):
    def search(self, query: str, k: int = 2) -> list[Entry]: ...


_STOP = set(
    "a an the is are was do does i my me to of for in on and or can how what when which who "
    "will would should it you your we be with at by from this that there get have has".split()
)
# Tiny synonym map so common phrasings still match (query arrives in English).
_SYN = {
    "guarantee": "warranty", "cost": "price", "charges": "price", "charge": "price",
    "fees": "price", "phone": "number", "helpline": "number", "contact": "number",
    "servicing": "service", "maintenance": "service", "breakdown": "roadside",
    "towing": "roadside", "premium": "nexa", "showroom": "arena", "documents": "bring",
    "licence": "bring", "license": "bring", "reschedule": "cancel", "pickup": "pick-up",
    "free": "free", "km": "km", "prices": "price", "pay": "payment", "upi": "payment",
}


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9\-]+", text.lower())
    out = []
    for w in words:
        if w in _STOP:
            continue
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]  # crude plural strip: services -> service
        out.append(_SYN.get(w, w))
    return out


class KeywordKB:
    def __init__(self, path: Path):
        self.entries: list[Entry] = []
        text = path.read_text(encoding="utf-8")
        for block in text.split("\n## ")[1:]:
            q, _, rest = block.partition("\n")
            answer = rest.split("\nSource:")[0].strip()
            self.entries.append(Entry(q.strip(), answer))

    def search(self, query: str, k: int = 2) -> list[Entry]:
        q = set(_tokens(query))
        if not q:
            return []
        # Price / offer questions are never answered from the KB (they depend on city, variant
        # and date): point to the "dealer will confirm" entry, unless it is about service cost.
        if q & {"price", "on-road", "onroad", "ex-showroom", "discount", "offer", "emi"} and not (
            q & {"service", "warranty", "plan", "maintenance"}
        ):
            return [e for e in self.entries if e.question.startswith("Will the dealer confirm")][:1]
        scored = []
        for e in self.entries:
            qt, at = set(_tokens(e.question)), set(_tokens(e.answer))
            score = 2 * len(q & qt) + len(q & at)
            if score:
                scored.append((score, e))
        scored.sort(key=lambda x: -x[0])
        # Require a minimum match so unrelated questions return nothing -> "I don't know"
        return [e for s, e in scored[:k] if s >= 2]


def get_knowledge_base(backend: str, file: str) -> KnowledgeBase:
    path = Path(__file__).parent / file
    if backend == "keyword":
        return KeywordKB(path)
    raise ValueError(f"Unknown knowledge backend '{backend}'")
