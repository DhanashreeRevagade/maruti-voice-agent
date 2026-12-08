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
from ..knowledge import trims as TR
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
Maruti's page does not state it and offer the dealer or the Maruti website comparison. When the caller asks what cars there are, or names any need (a budget, seats, a fuel, city or highway,
bad roads), answer at once: search_faq for the line-up, budget, seating or road entries, and
suggest_models to match their needs. Only when they ask "which car should I buy?" with no need and no model named,
ask at most two short questions (budget, and city or highway driving or family size) first. General points about fuels may come from general car
knowledge, labelled as general; every Maruti fact comes from the tools. Never say a car is the best.
A field marked
"not stated on Maruti's official page" is unknown, not "no". A field marked "not offered" is a verified no:
say plainly that the car does not have it on any variant, without sending it to the dealer. Say which showroom network sells the car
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
    s.last_model = m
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
    trim_text = ""
    if m in TR.TRIMS:
        await R.emit(s, {"card": "trims", "status": R.SUCCESS, "source": TR.TRIMS[m]["url"],
                         "title": f"What each {m} trim adds ({TR.label(m)})",
                         "columns": ["Trim", "Builds on", "Features"], "rows": TR.rows(m)})
        trim_text = ("\nTrim features, " + TR.label(m) + " (say 'as listed by " + TR.TRIMS[m]["site"]
                     + "' if you use them): " + TR.describe(m))
    return R.text(
        "VARIANTS", R.SUCCESS,
        f"SAY NOW, in the caller's language, in 2 or 3 short sentences, from this summary only: {s.brief} Do NOT read "
        "out the variant list; say the full list with prices is on the screen, and ask what matters to them (budget, "
        "automatic, CNG or a feature) so you can name the one or two variants that fit. Prices are ex-showroom; the "
        "dealer confirms the on-road price and waiting period.\nAll variants (use only to answer a follow-up): "
        + "; ".join(f"{r[0]}: {r[1]}, {r[2]}, {r[3]}, {r[4]}" for r in VR.table(m)) + trim_text)


@function_tool
async def compare_variants(context: RunContext[CallState], car_model: str, variant_a: str, variant_b: str,
                           car_model_b: str = "") -> str:
    """Compare two variants (for example base and top, ZXi and ZXi+, or a Baleno variant with a Swift
    variant) from Maruti's price pages: price, fuel, gearbox and the features the page shows. Never
    invents a difference.

    Args:
        car_model: model of variant_a, e.g. Swift
        variant_a: variant name such as VXi or ZXi+ AMT, or "base" / "top"
        variant_b: variant name, or "base" / "top"
        car_model_b: model of variant_b if it is a different model (e.g. Baleno), else empty
    """
    s = context.userdata
    m = _norm(car_model)
    m2 = _norm(car_model_b) if slots.clean(car_model_b) else m
    if not m or m not in F.MODELS or not m2 or m2 not in F.MODELS:
        return R.text("UNKNOWN_MODEL", R.VALIDATION_FAILURE, f"Current models: {', '.join(slots.TEST_DRIVE_MODELS)}.")
    s.last_model = m2
    a, b = VR.find(m, variant_a), VR.find(m2, variant_b)
    names = "; ".join(f"{mm}: " + ", ".join(r[0] for r in VR.V.get(mm, [])) for mm in dict.fromkeys([m, m2]))
    if not a or not b or a == b or not a[3] or not b[3]:
        await R.emit(s, {"card": "compare", "status": R.NO_RESULTS, "source": F.MODELS[m]["url"],
                         "title": f"{m} variants", "columns": [variant_a, variant_b],
                         "rows": [["Variant details", F.NOT_STATED, F.NOT_STATED]]})
        return R.text("VARIANT_DATA_MISSING", R.NO_RESULTS,
                      f"No verified comparison for those variants on Maruti's price page. Variants listed: {names}. "
                      "If the caller named a variant not in this list, ask which of these they mean; otherwise say the "
                      "page does not state it, give no variant details of your own, and offer the dealer.")
    if m2 != m:  # label each side with its model
        a, b = (f"{m} {a[0]}",) + tuple(a[1:]), (f"{m2} {b[0]}",) + tuple(b[1:])
    a, b = sorted((a, b), key=lambda r: r[3])
    extra, trim_note = [], ""
    ta, tb = (TR.trim_of(m, a[0]), TR.trim_of(m, b[0])) if m2 == m else (None, None)
    if ta and tb and ta != tb:
        more, less = TR.difference(m, ta, tb)
        if more:
            extra.append([f"{b[0]} adds ({TR.TRIMS[m]['site']})", "-", ", ".join(more)])
        if less:
            extra.append([f"Only in {a[0]} ({TR.TRIMS[m]['site']})", ", ".join(less), "-"])
        trim_note = (f" Trim features below are {TR.label(m)}: if you mention them, say 'as listed by "
                     f"{TR.TRIMS[m]['site']}' and that the dealer confirms.")
    rows = [["Fuel", a[1], b[1]], ["Gearbox", "Automatic" if a[2] == "AT" else "Manual", "Automatic" if b[2] == "AT" else "Manual"],
            ["Ex-showroom price", VR.lakh(a[3]), VR.lakh(b[3])], ["Shown on the price page", a[4] or "-", b[4] or "-"]] + extra
    await R.emit(s, {"card": "compare", "status": R.SUCCESS, "mixed": bool(extra),
                     "source": "Maruti's official price page" + (f"; trim features: {TR.TRIMS[m]['url']}" if extra else ""),
                     "title": f"{a[0]} and {b[0]}" if m2 != m else f"{m}: {a[0]} and {b[0]}", "columns": [a[0], b[0]], "rows": rows})
    gap = VR.rupees(b[3] - a[3])
    return R.text(
        "VARIANT_COMPARISON", R.SUCCESS,
        f"From Maruti's price page. The {b[0]} costs {gap} more ex-showroom than the {a[0]}. Say in one or two short "
        "sentences, starting with the price difference in rupees, what it brings (fuel, gearbox, the features shown), only from these rows. Do NOT rank "
        "them or choose for the caller. Features not listed here are not verified: the dealer confirms the full list." + trim_note + "\n"
        + "\n".join(f"{r[0]}: {a[0]}: {r[1]} | {b[0]}: {r[2]}" for r in rows))


def _split_variant(kb, arg: str) -> tuple[str | None, str]:
    """"Swift ZXi+ MT" -> ("Swift", "ZXi+ MT"). The model Riya passes is often a model plus a variant."""
    import re

    named = kb.named_models(arg) if kb and hasattr(kb, "named_models") else []
    m = named[0] if named else _norm(arg)
    if not m:
        return None, ""
    pat = r"[\s\-]*".join(re.escape(ch) for ch in re.sub(r"[\s\-]", "", m))
    tail = re.sub(pat, " ", arg, count=1, flags=re.I).strip(" -,")
    return m, re.sub(r"\s+", " ", tail)


@function_tool
async def compare_models(context: RunContext[CallState], car_model_a: str, car_model_b: str) -> str:
    """Side-by-side verified facts for two Maruti models (facts only, never a ranking). Pass model names
    only; to compare variants (ZXi+ vs ZXi, or a Swift variant with a Baleno variant) use compare_variants.

    Args:
        car_model_a: first model, e.g. Swift
        car_model_b: second model, e.g. Baleno
    """
    s = context.userdata
    (ma, va), (mb, vb) = _split_variant(s.kb, car_model_a), _split_variant(s.kb, car_model_b)
    if ma and mb and (va or vb or ma == mb) and (va or vb):
        # the model named a variant (or two variants of one model): compare the variants, not an error
        fn = getattr(compare_variants, "__wrapped__", None) or getattr(compare_variants, "_func", None) or compare_variants
        return await fn(context, ma, va or "base", vb or "base", mb if mb != ma else "")
    a, b = _norm(car_model_a), _norm(car_model_b)
    bad = [x for x, y in ((car_model_a, a), (car_model_b, b)) if not y or y not in F.MODELS]
    if bad or a == b:
        return R.text("UNKNOWN_MODEL", R.VALIDATION_FAILURE,
                      "These are not two different current Maruti models. Do not say sorry or that you cannot compare: "
                      "ask which two models, or which two variants of one model, the caller wants to compare. Current models: "
                      + ", ".join(slots.TEST_DRIVE_MODELS) + ".")
    s.last_model = b
    rows = F.comparison(a, b)
    await R.emit(s, {"card": "compare", "status": R.SUCCESS, "source": "Maruti's official model pages",
                     "title": f"{a} and {b}", "columns": [a, b], "rows": [list(r) for r in rows]})
    body = "\n".join(f"{label}: {a}: {va} | {b}: {vb}" for label, va, vb in rows)
    return R.text(
        "COMPARISON", R.SUCCESS,
        f"Facts from Maruti's official pages, side by side. SAY NOW, in one or two sentences, the 2 or 3 differences "
        f"that matter (price, fuel, seats or a headline feature) and which showroom sells each ({a}: "
        f"{F.MODELS[a]['network']}, {b}: {F.MODELS[b]['network']}); do not ask questions before answering. Do NOT rank the cars or pick one for the caller. 'Not stated on Maruti's "
        f"official page' means unknown, not 'no': the dealer will confirm. Prices are ex-showroom starting prices.\n{body}")


BODY = {"suv": ("suv",), "hatchback": ("hatchback",), "sedan": ("sedan",), "mpv": ("mpv", "van"), "van": ("van",)}
FUEL = {"cng": lambda f, t: "CNG" in f, "strong hybrid": lambda f, t: "Strong Hybrid" in f,
        "hybrid": lambda f, t: "Hybrid" in f, "electric": lambda f, t: "Electric" in f,
        "ev": lambda f, t: "Electric" in f, "petrol": lambda f, t: "Petrol" in f}
VFUEL = {"cng": (VR.CNG,), "strong hybrid": (VR.HY,), "hybrid": (VR.HY, VR.SH), "petrol": (VR.P, VR.SH),
         "electric": (VR.EV,), "ev": (VR.EV,)}


def _seats_max(m: str) -> int:
    nums = [int(x) for x in __import__("re").findall(r"\d", str(F.MODELS[m].get("seats") or ""))]
    return max(nums) if nums else 0


def _from_price(m: str, fuel: str = "", automatic: bool = False) -> int:
    rows = [r for r in VR.V.get(m, []) if r[3] and "Ambulance" not in r[0]
            and (not fuel or r[1] in VFUEL.get(fuel, ())) and (not automatic or r[2] == "AT")]
    if rows:
        return min(r[3] for r in rows)
    digits = "".join(ch for ch in F.MODELS[m]["price"].split("(")[0] if ch.isdigit())
    return int(digits) if digits and not fuel and not automatic else 0


LANG = {"hi": "Hindi", "mr": "Marathi", "en": "English"}


def _num(v) -> float:
    """'20', '20 lakh', 20, 'null' or '' -> a number (0 when nothing usable)."""
    m = __import__("re").search(r"\d+(?:\.\d+)?", str(v or ""))
    return float(m.group(0)) if m else 0.0


def fuel_guidance(use: str, daily_km: int) -> str:
    """General car knowledge (not Maruti specific) about which fuel suits which use."""
    u = (use or "").lower()
    city = "city" in u or "शहर" in u or (daily_km and daily_km <= 50)
    hw = "highway" in u or "हाईवे" in u or "long" in u or daily_km > 80
    if city and not hw:
        return ("General car knowledge: for mostly short city driving, an electric car charged at home has the lowest running "
                "cost per km, strong hybrids save the most fuel in stop-go traffic, and CNG is a low running-cost option where CNG "
                "pumps are near; an automatic is easier in traffic.")
    if hw and not city:
        return ("General car knowledge: for long highway runs, petrol or CNG cars refuel quickly anywhere, strong hybrids "
                "still save fuel, and an electric car needs fast-charging stops on longer trips.")
    return ("General car knowledge: high daily running favours lower running-cost options like CNG, strong hybrid or electric; "
            "low running makes the purchase price matter more than the fuel cost.")


@function_tool
async def suggest_models(context: RunContext[CallState], budget_lakh: str = "", seats: str = "", fuel: str = "",
                         body_type: str = "", automatic: str = "", use: str = "", daily_km: str = "") -> str:
    """Suggest 2 or 3 Maruti models that MATCH what the caller said they need, from verified facts only
    (price page, seats, fuel, body type). Call it after you know at least the budget or the use. Never a
    ranking or your own opinion: every reason is a fact that matches the caller's need.

    Args:
        budget_lakh: maximum ex-showroom budget in lakh rupees, 0 if not given
        seats: seats needed, 0 if not given
        fuel: petrol, cng, hybrid, strong hybrid, electric, or empty
        body_type: suv, hatchback, sedan, mpv, or empty
        automatic: true if the caller wants an automatic
        use: how they drive, for example "city", "highway", "both", "rough roads"
        daily_km: rough km per day, 0 if not given
    """
    s = context.userdata
    # The model sometimes sends "null", "false" or "20" as text: read every argument leniently
    budget_lakh, seats, daily_km = _num(budget_lakh), int(_num(seats)), int(_num(daily_km))
    automatic = str(automatic).strip().lower() in ("true", "yes", "1", "automatic", "at")
    fuel, body_type, use = slots.clean(fuel) or "", slots.clean(body_type) or "", slots.clean(use) or ""
    fuel = (fuel or "").lower().strip()
    fuel = "electric" if fuel == "ev" else fuel
    body = (body_type or "").lower().strip()
    out = []
    for m, f in F.MODELS.items():
        if fuel and fuel in FUEL and not FUEL[fuel](f["fuels"] or "", f["transmissions"] or ""):
            continue
        if body in BODY and not any(b in (f["body"] or "").lower() for b in BODY[body]):
            continue
        if seats and seats > 5 and _seats_max(m) < seats:
            continue
        price = _from_price(m, fuel if fuel in VFUEL else "", automatic)
        if automatic and not price:
            continue
        if budget_lakh and (not price or price > budget_lakh * 100000):
            continue
        out.append((m, price))
    if "rough" in (use or "").lower() or "bad road" in (use or "").lower():
        out.sort(key=lambda x: -int("".join(c for c in str(F.MODELS[x[0]].get("clearance") or "0") if c.isdigit())[:3] or 0))
    elif budget_lakh:
        out.sort(key=lambda x: -x[1])  # closest to the budget first: the most car the budget covers
    else:
        out.sort(key=lambda x: x[1] or 10**9)
    picks = out[:3]
    general = fuel_guidance(use, daily_km) if (use or daily_km) else ""
    if not picks:
        await R.emit(s, {"card": "compare", "status": R.NO_RESULTS, "source": "Maruti's official model and price pages",
                         "title": "Models matching your needs", "columns": ["", ""], "rows": [["Matches", "none", "-"]]})
        return R.text("NO_MATCH", R.NO_RESULTS, "No current Maruti model matches all of these needs on the official pages. "
                      "Say so and ask which need could be relaxed (budget, fuel, seats or automatic). " + general)
    rows = []
    lines = []
    for m, price in picks:
        f = F.MODELS[m]
        why = [f"{f['network']}", (f["body"] or ""), f"from {VR.lakh(price)} ex-showroom" if price else "price: dealer confirms",
               f"seats {f['seats']}" if f.get("seats") else "", f"fuel: {f['fuels']}"]
        if f.get("clearance") and "rough" in (use or "").lower():
            why.append(f"ground clearance {f['clearance']}")
        lines.append(f"{m}: " + "; ".join(w for w in why if w))
        rows.append([m, f["network"], f["body"] or "-", VR.lakh(price) if price else "dealer confirms", f["fuels"] or "-"])
    await R.emit(s, {"card": "variants", "status": R.SUCCESS, "source": "Maruti's official model and price pages",
                     "title": "Models that match what you said",
                     "columns": ["Model", "Showroom", "Type", "From (ex-showroom)", "Fuel"], "rows": rows})
    return R.text(
        "MATCHES", R.SUCCESS,
        f"These models match the caller's stated needs on Maruti's official pages. SAY NOW, in {LANG.get(s.reply_lang, 'the caller\'s language')}, "
        "in two short sentences: name the matches and the one fact each that meets their need (price within budget, seats, fuel). "
        + ("You may first give the general point below in one short sentence, labelled as general advice. " if general else
           "Add no general claims of your own. ")
        + "Do NOT call any model the best or say which you prefer; offer details, a comparison or a test drive. "
        "Arena and NEXA are different showroom networks that sell different models, NEXA being Maruti's premium retail "
        "format with relationship managers.\n" + "\n".join(lines) + ("\n" + general if general else ""))


TOOLS = [get_model_details, compare_models, compare_variants, suggest_models]
