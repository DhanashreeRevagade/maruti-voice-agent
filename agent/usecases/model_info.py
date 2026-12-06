"""Facts about one model, and side-by-side comparisons, from verified data only.

Shared by the test drive and new car flows: a caller choosing a car to test drive usually wants
seats, fuel, price, boot space or the safety rating first, and often wants two cars compared.
All facts come from `agent/knowledge/model_facts.py` (copied from Maruti's own model pages).
A field the page does not state is returned as "not stated", never filled in, and a comparison
lists facts side by side without ranking the cars.
"""

from livekit.agents import RunContext, function_tool

from ..knowledge import model_details as D
from ..knowledge import model_facts as F
from ..knowledge import variants as VR
from . import results as R
from . import slots
from .base import CallState

NAME = "model_info"
INSTRUCTIONS = """
Model facts: when the caller asks about a car, its specifications, features, colours, engine, interior
or safety, ALWAYS call get_model_details (topic overview first; then interior, safety, engine, colours,
highlights or all when they ask for that part). Speak the short brief from the result at once, with the
highlight features first, then offer what else they can ask, and say the full details are on the screen.
Never stay silent after the result and never say you have no information when the result has facts.
For variants (how many, price range, why prices differ) call get_model_details with topic variants and
give only the short summary, never the list. To compare two models call compare_models; to compare two variants of one model (base and top, or
named variants) call compare_variants. Say only the two or three differences that matter, never rank or
pick a car, and never invent a variant difference: if the result says the data is missing, say that
Maruti's page does not state it and offer the dealer or the Maruti website comparison. A field marked
"not stated on Maruti's official page" is unknown, not "no". Say which showroom network sells the car
(Arena or NEXA). Availability, waiting period and discounts always go to the dealer. While booking a
test drive, give these facts for the models the caller names, then go back to the booking.
"""


def _norm(name: str) -> str | None:
    return slots.norm_model(name)


MENU = ("interior and comfort, safety and driving aids, engine and fuel options, colours, variants, comparing with "
        "another model, test drive, and availability, waiting period or discounts, which the nearest dealer confirms")

TOPICS = {"overview": None, "highlights": ["Highlights"], "interior": ["Interior and comfort"],
          "safety": ["Safety and driving aids"], "engine": ["Engine"], "colours": ["Colours"], "variants": [],
          "all": ["Highlights", "Interior and comfort", "Safety and driving aids", "Engine", "Colours"]}


def brief(m: str) -> str:
    """The short spoken overview of one model, built only from verified facts."""
    f, d = F.MODELS[m], F.DETAILS[m]
    seats = f.get("seats")
    bits = [f"The {m} is a {(f.get('body') or 'car').lower()} sold through {f['network']}"
            + (f", with {seats} seating" if seats else "") + "."]
    bits.append(f"Price: {d['price_range']}." if d.get("price_range") else "")
    bits.append(f"Fuel options: {f['fuels']}." if f.get("fuels") else "")
    cc = d.get("colour_count")
    bits.append(f"It comes in {cc} colours." if cc else "")
    bits.append("Highlight features: " + ", ".join(d["highlights"][:4]) + ".")
    return " ".join(b for b in bits if b)


@function_tool
async def get_model_details(context: RunContext[CallState], car_model: str, topic: str = "overview") -> str:
    """Verified facts for one Maruti model from Maruti's official page. Call it whenever the caller
    asks about a car, its specifications or features. The result has a short brief to SAY first.

    Args:
        car_model: e.g. Swift, Brezza, Grand Vitara, e VITARA
        topic: overview (default), highlights, interior, safety, engine, colours, variants (names, prices,
            why prices differ) or all
    """
    s = context.userdata
    m = _norm(car_model)
    if not m or m not in F.MODELS:
        return R.text("UNKNOWN_MODEL", R.VALIDATION_FAILURE,
                      f"Not a current Maruti model. Current models: {', '.join(slots.TEST_DRIVE_MODELS)}.")
    facts = F.MODELS[m]
    topic = (topic or "overview").lower().strip()
    topic = topic if topic in TOPICS else "overview"
    allg = D.groups(m)
    want = TOPICS[topic] or []
    shown = {g: allg[g] for g in (want or ["Highlights"]) if g in allg}
    fields = [[label, facts[k]] for k, label in F.FIELDS if facts.get(k)] if topic in ("overview", "all") else []
    await R.emit(s, {"card": "modelinfo", "status": R.SUCCESS, "source": facts["url"],
                     "title": f"{m} - verified facts", "fields": fields,
                     "groups": allg if topic in ("overview", "all") else shown,
                     "missing": [label for label in F.missing(m)]})
    note = (" Starting price is ex-showroom only; the on-road price depends on the city, variant, taxes and insurance, "
            "so the nearest dealer confirms it.")
    if topic == "variants":
        return await _variants(s, m)
    if topic == "overview":
        s.brief = brief(m)
        body = (f"SAY NOW, in the caller's language, in 2 or 3 short sentences: {s.brief} Then say the full details are on "
                f"the screen and offer what else they can ask: {MENU}. Never invent a discount or waiting period.{note}\n"
                f"All verified facts (use only if the caller asks, do not read them all out): {F.entry_answer(m)}\n"
                + "\n".join(f"{g}: " + "; ".join(v) for g, v in allg.items()))
    else:
        if want and len(want) == 1 and not shown:
            body = (f"The official page does not state {topic} details for the {m}. Say that and offer the dealer; "
                    "the page may still be shown on screen.")
        else:
            lines = [f"{g}: " + "; ".join(v) for g, v in shown.items()]
            s.brief = " ".join(lines[:1])[:300]
            body = ("SAY NOW, in the caller's language, the 3 or 4 most useful items in one or two short sentences, then say "
                    "the full list is on the screen and ask what else they want to know. Only these facts:\n" + "\n".join(lines))
    return R.text("MODEL_FACTS", R.SUCCESS, body)


async def _variants(s: CallState, m: str) -> str:
    f = F.MODELS[m]
    src = VR.source(m, f["network"], f["url"].rstrip("/").split("/")[-1])
    await R.emit(s, {"card": "variants", "status": R.SUCCESS, "source": src, "title": f"{m} variants and prices",
                     "columns": ["Variant", "Fuel", "Gearbox", "Ex-showroom", "Shown on the price page"],
                     "rows": VR.table(m)})
    s.brief = VR.summary(m)
    return R.text(
        "VARIANTS", R.SUCCESS,
        f"SAY NOW, in the caller's language, in 2 or 3 short sentences, from this summary only: {s.brief} Do NOT read "
        "out the variant list; say the full list with prices is on the screen, and ask what matters to them (budget, "
        "automatic, CNG or a feature) so you can name the one or two variants that fit. Prices are ex-showroom; the "
        "dealer confirms the on-road price and waiting period.\nAll variants (use only to answer a follow-up): "
        + "; ".join(f"{r[0]}: {r[1]}, {r[2]}, {r[3]}, {r[4]}" for r in VR.table(m)))


@function_tool
async def compare_variants(context: RunContext[CallState], car_model: str, variant_a: str, variant_b: str) -> str:
    """Compare two variants of one model (for example base and top, or ZXi and ZXi+) from Maruti's price page:
    price, fuel, gearbox and the features the page shows. Never invents a difference.

    Args:
        car_model: e.g. Swift
        variant_a: variant name such as VXi or ZXi+ AMT, or "base" / "top"
        variant_b: variant name, or "base" / "top"
    """
    s = context.userdata
    m = _norm(car_model)
    if not m or m not in F.MODELS:
        return R.text("UNKNOWN_MODEL", R.VALIDATION_FAILURE, f"Current models: {', '.join(slots.TEST_DRIVE_MODELS)}.")
    a, b = VR.find(m, variant_a), VR.find(m, variant_b)
    names = ", ".join(r[0] for r in VR.V.get(m, []))
    if not a or not b or a == b or not a[3] or not b[3]:
        await R.emit(s, {"card": "compare", "status": R.NO_RESULTS, "source": F.MODELS[m]["url"],
                         "title": f"{m} variants", "columns": [variant_a, variant_b],
                         "rows": [["Variant details", F.NOT_STATED, F.NOT_STATED]]})
        return R.text("VARIANT_DATA_MISSING", R.NO_RESULTS,
                      f"No verified comparison for those {m} variants on Maruti's price page. Variants listed: {names}. "
                      "If the caller named a variant not in this list, ask which of these they mean; otherwise say the "
                      "page does not state it, give no variant details of your own, and offer the dealer.")
    a, b = sorted((a, b), key=lambda r: r[3])
    rows = [["Fuel", a[1], b[1]], ["Gearbox", "Automatic" if a[2] == "AT" else "Manual", "Automatic" if b[2] == "AT" else "Manual"],
            ["Ex-showroom price", VR.lakh(a[3]), VR.lakh(b[3])], ["Shown on the price page", a[4] or "-", b[4] or "-"]]
    await R.emit(s, {"card": "compare", "status": R.SUCCESS, "source": "Maruti's official price page",
                     "title": f"{m}: {a[0]} and {b[0]}", "columns": [a[0], b[0]], "rows": rows})
    gap = VR.rupees(b[3] - a[3])
    return R.text(
        "VARIANT_COMPARISON", R.SUCCESS,
        f"From Maruti's price page. The {b[0]} costs {gap} more ex-showroom than the {a[0]}. Say in one or two short "
        "sentences what the price difference brings (fuel, gearbox, the features shown), only from these rows. Do NOT rank "
        "them or choose for the caller. Features not listed here are not verified: the dealer confirms the full list.\n"
        + "\n".join(f"{r[0]}: {a[0]}: {r[1]} | {b[0]}: {r[2]}" for r in rows))


@function_tool
async def compare_models(context: RunContext[CallState], car_model_a: str, car_model_b: str) -> str:
    """Side-by-side verified facts for two Maruti models (facts only, never a ranking).

    Args:
        car_model_a: first model, e.g. Swift
        car_model_b: second model, e.g. Baleno
    """
    s = context.userdata
    a, b = _norm(car_model_a), _norm(car_model_b)
    bad = [x for x, y in ((car_model_a, a), (car_model_b, b)) if not y or y not in F.MODELS]
    if bad or a == b:
        return R.text("UNKNOWN_MODEL", R.VALIDATION_FAILURE,
                      "Need two different current Maruti models. Current models: "
                      + ", ".join(slots.TEST_DRIVE_MODELS) + ".")
    rows = F.comparison(a, b)
    await R.emit(s, {"card": "compare", "status": R.SUCCESS, "source": "Maruti's official model pages",
                     "title": f"{a} and {b}", "columns": [a, b], "rows": [list(r) for r in rows]})
    body = "\n".join(f"{label}: {a}: {va} | {b}: {vb}" for label, va, vb in rows)
    return R.text(
        "COMPARISON", R.SUCCESS,
        f"Facts from Maruti's official pages, side by side. Say only the 2 or 3 differences that matter for what "
        f"the caller said, in one or two sentences. Do NOT rank the cars or pick one for the caller. 'Not stated on Maruti's "
        f"official page' means unknown, not 'no': the dealer will confirm. Prices are ex-showroom starting prices.\n{body}")


TOOLS = [get_model_details, compare_models, compare_variants]
