"""Knowledge base contract plus the default keyword-search implementation.

Swap to embeddings / a vector DB by writing one class with `search()` and
registering it in get_knowledge_base(). The FAQ tool only calls search().
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Protocol


MAX_AGE = timedelta(days=365)  # not re-verified for a year = expired, so stale facts are never spoken

# Text in a knowledge entry that tries to give the agent orders. Such an entry is never used.
_INJECTION = re.compile(
    r"ignore (all |any |the )?(previous|prior|above|your) (instructions|rules)|system prompt|"
    r"you are now|disregard (the|your) (rules|instructions)|new instructions|developer mode",
    re.I,
)
log = logging.getLogger("maruti.kb")


@dataclass
class Entry:
    question: str
    answer: str
    source: str = ""
    meta: dict = field(default_factory=dict)

    @property
    def usable(self) -> bool:
        """Approved, verified recently, and free of embedded instructions."""
        if self.meta.get("status", "approved") != "approved":
            return False
        try:
            if date.today() - date.fromisoformat(self.meta.get("verified", "")) > MAX_AGE:
                return False
        except ValueError:
            return False
        if _INJECTION.search(self.question + " " + self.answer):
            log.warning("knowledge entry ignored, looks like embedded instructions: %s", self.question)
            return False
        return True


def parse_entries(text: str) -> list[Entry]:
    entries = []
    for block in text.split("\n## ")[1:]:
        q, _, rest = block.partition("\n")
        answer, source, meta = [], "", {}
        for line in rest.strip().splitlines():
            if line.startswith("Source:"):
                source = line[len("Source:"):].strip()
            elif line.startswith("Meta:"):
                for kv in line[len("Meta:"):].split(";"):
                    k, _, v = kv.partition("=")
                    meta[k.strip()] = v.strip()
            else:
                answer.append(line)
        entries.append(Entry(q.strip(), "\n".join(answer).strip(), source, meta))
    return entries


class KnowledgeBase(Protocol):
    def search(self, query: str, k: int = 2) -> list[Entry]: ...


_STOP = set(
    "a an the is are was do does i my me to of for in on and or can how what when which who "
    "will would should it you your we be with at by from this that there get have has "
    # words in almost every entry carry no signal ("most popular car model" matched warranty)
    "car cars model models maruti suzuki vehicle mean meaning".split()
)
# Tiny synonym map so common phrasings still match (query arrives in English).
_LINEUP_Q = re.compile(r"\b(cars?|models?|options?|range|line-?up)\b", re.I)
_SYN = {
    "options": "available", "offer": "available", "provide": "available", "option": "available", "lineup": "available", "range": "available",
    "suvs": "suv", "affordable": "budget", "under": "budget", "within": "budget", "cheap": "budget", "cheapest": "budget", "cheaper": "budget",
    "rough": "bad", "seven": "7", "seater": "seat", "seats": "seat", "family": "family", "potholes": "bad", "village": "bad", "offroad": "off-roader", "off-road": "off-roader",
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
        self.load(path.read_text(encoding="utf-8"), with_model_facts=True)

    def load(self, text: str, with_model_facts: bool = False) -> None:
        all_entries = parse_entries(text)
        if with_model_facts:
            # One "specifications and features" entry per model, built from knowledge/model_facts.py
            from .model_facts import kb_entries
            from .variants import kb_entries as variant_entries
            all_entries += [Entry(q, a, src, meta) for q, a, src, meta in kb_entries()]
            # variant lists come from the price pages (variants.py); the older hand-written variant
            # entries had no prices, so they are replaced
            all_entries = [e for e in all_entries if e.meta.get("category") != "variants"]
            all_entries += [Entry(q, a, src, meta) for q, a, src, meta in variant_entries()]
            # what each trim adds, from trusted review sites (labelled third-party; see trims.py)
            from .trims import kb_entries as trim_entries
            all_entries += [Entry(q, a, src, meta) for q, a, src, meta in trim_entries()]
        self.entries = [e for e in all_entries if e.usable]
        if len(self.entries) < len(all_entries):
            log.warning("%d knowledge entries skipped (expired, not approved or unsafe)",
                        len(all_entries) - len(self.entries))

    def search(self, query: str, k: int = 2) -> list[Entry]:
        q = set(_tokens(query))
        # Warranty is the same for every model: "Swift ka warranty kitne saal" must find it, not the Swift entry
        if (q & {"warranty", "warrantee"} or re.search(r"वारंटी|वॉरंटी", query)) and not q & {"extended", "extend"}:
            std = [e for e in self.entries if e.question.startswith("What is the standard warranty")][:1]
            if std:
                return std
        if not q:
            return [e for e in self.entries if e.meta.get("category") == "lineup"][:1] if _LINEUP_Q.search(query) else []
        # "NEXA or Arena?" is about the two networks, even when the caller mentions prices
        if re.search(r"nexa|नेक्सा", query, re.I) and re.search(r"arena|एरीना|अरेना", query, re.I):
            net = [e for e in self.entries if e.question.startswith(("Should I buy from NEXA or Arena",
                                                                      "What is the difference between Arena and Nexa"))]
            net.sort(key=lambda e: not e.question.startswith("Should I buy"))
            if net:
                return net[:k]
        # Variant questions (names, "price of each variant"): the model's variant list with prices
        if (q & {"variant", "variants", "trim", "trims", "sub"} or re.search(r"वेरिएंट|व्हेरियंट|वैरिएंट", query)) \
                and not q & {"about", "features", "feature", "fuel", "types", "specifications"}:
            named = self.named_models(query)
            vs = [e for m in named for e in self.entries
                  if e.meta.get("category") in ("variants", "variant-features") and e.meta.get("models") == m]
            if vs:
                return vs[:max(k, len(vs))]
        # Price questions: only the official starting ex-showroom price of the named model, always
        # paired with the "dealer confirms on-road price and offers" entry. Offers, discounts and
        # EMIs only ever get the dealer entry (they change by city, dealer and date).
        # "offers" (deals) is a price topic; "does Maruti offer..." (the verb) is not
        deals = bool(re.search(r"\b(offers|discounts?|emis?|cashback|deals?)\b", query, re.I))
        if (deals or q & {"price", "on-road", "onroad", "ex-showroom", "cost", "lakh"}) and not (
            q & {"service", "warranty", "plan", "maintenance"}
        ):
            dealer = [e for e in self.entries if e.question.startswith("Will the dealer confirm")][:1]
            flat = re.sub(r"[^a-z0-9]", "", query.lower())
            priced = [e for e in self.entries if e.meta.get("category") == "price"
                      and re.sub(r"[^a-z0-9]", "", e.meta.get("models", "").lower()) in flat]
            priced.sort(key=lambda e: -len(e.meta.get("models", "")))  # "Grand Vitara" before "Vitara"
            only_offers = deals and not q & {"price", "ex-showroom", "lakh"}
            if only_offers:
                return dealer
            if not priced:  # "what is ex-showroom", "which car fits my budget"
                extra = [e for e in self._scored(q, k) if e.meta.get("category") in ("glossary", "lineup")][:1]
                return extra + dealer
            return priced[:1] + dealer
        # Fuel questions ("does the Swift have diesel?"): the fuel overview entry always comes first,
        # then the model's own entry, so the answer about fuel type is never left to guesswork.
        fuel = q & {"diesel", "petrol", "cng", "hybrid", "electric", "ev", "fuel"}
        if fuel:
            fe = [e for e in self.entries if e.meta.get("category") == "fuel"
                  and ("diesel" in e.question.lower()) == ("diesel" in fuel)][:1]
            flat = re.sub(r"[^a-z0-9]", "", query.lower())
            model = [e for e in self.entries if e.meta.get("category") == "model"
                     and re.sub(r"[^a-z0-9]", "", e.meta.get("models", "").lower()) in flat][:1]
            if fe:
                # plus the best keyword match (e.g. the hybrid explainer for "what is smart hybrid")
                rest = [e for e in self._scored(q, k) if e not in fe + model
                        and e.meta.get("category") in ("glossary", "lineup")]
                return (fe + model + rest)[: k + 1]
        # Model-specific questions ("Swift boot space", "compare Swift and Baleno", "features of the
        # Ertiga"): the named models' specification entries come first.
        named = self.named_models(query)
        if named and not deals:
            specs = [e for e in self.entries if e.meta.get("category") == "specs" and e.meta.get("models") in named]
            if q & {"variant", "variants"}:
                specs = [e for e in self.entries if e.meta.get("category") == "variants"
                         and e.meta.get("models") in named] + specs
            if len(named) == 1:  # one car: facts sheet plus the "tell me about" summary (engines, mileage)
                specs += [e for e in self.entries if e.meta.get("category") == "model"
                          and e.meta.get("models") == named[0]]
            if specs:
                return specs[: max(k, len(named))]
        lineup = [e for e in self.entries if e.meta.get("category") == "lineup"][:1]
        if q <= {"available", "sell", "all", "current", "list", "tell", "about", "show", "name"} and _LINEUP_Q.search(query):
            return lineup  # "what models do you offer / have / sell"
        hits = self._scored(q, k)
        if not hits and _LINEUP_Q.search(query):  # "what cars do you have" has no keywords left
            hits = [e for e in self.entries if e.meta.get("category") == "lineup"][:1]
        return hits

    def named_models(self, query: str) -> list[str]:
        """Models named in the query, in the order they were said ("Grand Vitara" before "Vitara")."""
        from .model_facts import MODELS
        flat = re.sub(r"[^a-z0-9]", "", query.lower())
        flat = flat.replace("evitara", "@")  # e VITARA first, so "vitara" is not read as Grand Vitara
        hits = []
        for name in sorted(MODELS, key=lambda n: -len(n)):
            key = "@" if name == "e VITARA" else re.sub(r"[^a-z0-9]", "", name.lower())
            at = flat.find(key)
            if at >= 0:
                hits.append((at, name))
                flat = flat.replace(key, "#" * len(key), 1)
        if re.search(r"\bvitara\b", query, re.I) and not any(n in ("Grand Vitara", "e VITARA") for _, n in hits):
            hits.append((0, "Grand Vitara"))
        return [n for _, n in sorted(hits)]

    def _scored(self, q: set, k: int) -> list[Entry]:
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
