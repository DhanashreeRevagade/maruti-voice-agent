"""Facts about one model, and side-by-side comparisons, from verified data only.

Shared by the test drive and new car flows: a caller choosing a car to test drive usually wants
seats, fuel, price, boot space or the safety rating first, and often wants two cars compared.
All facts come from `agent/knowledge/model_facts.py` (copied from Maruti's own model pages).
A field the page does not state is returned as "not stated", never filled in, and a comparison
lists facts side by side without ranking the cars.
"""

from livekit.agents import RunContext, function_tool

from ..knowledge import model_facts as F
from . import results as R
from . import slots
from .base import CallState

NAME = "model_info"
INSTRUCTIONS = """
Model facts: when the caller asks what a model is like (seats, fuel, price, boot space, colours,
safety rating, screen, sunroof, ADAS, size) or asks to compare two models, call get_model_details
or compare_models and answer only from the result. Pick the two or three facts that matter for
what they asked, in one or two short sentences, then offer more. A field marked "not stated on
Maruti's official page" is unknown, not "no": say the dealer will confirm it. Say which showroom
network sells the car (Arena or NEXA). In a comparison, name the differences that matter for
their priorities, never rank the cars or pick one for them, and ask what matters most to them.
While booking a test drive, if the caller is unsure about the model, give these facts for the
models they name, then go back to the booking.
"""


def _norm(name: str) -> str | None:
    return slots.norm_model(name)


@function_tool
async def get_model_details(context: RunContext[CallState], car_model: str) -> str:
    """Verified facts sheet for one Maruti model: showroom network, body type, seats, fuel,
    transmission, starting price, mileage, boot, clearance, colours, safety rating, airbags,
    touchscreen, sunroof and ADAS, from Maruti's official page.

    Args:
        car_model: e.g. Swift, Brezza, Grand Vitara, e VITARA
    """
    s = context.userdata
    m = _norm(car_model)
    if not m or m not in F.MODELS:
        return R.text("UNKNOWN_MODEL", R.VALIDATION_FAILURE,
                      f"Not a current Maruti model. Current models: {', '.join(slots.TEST_DRIVE_MODELS)}.")
    facts = F.MODELS[m]
    fields = [[label, facts[k]] for k, label in F.FIELDS if facts.get(k)]
    await R.emit(s, {"card": "modelinfo", "status": R.SUCCESS, "source": facts["url"],
                     "title": f"{m} - verified facts", "fields": fields,
                     "missing": [label for label in F.missing(m)]})
    return R.text(
        "MODEL_FACTS", R.SUCCESS,
        F.entry_answer(m) + " Starting price is ex-showroom only; the on-road price depends on the city, variant, "
        "taxes and insurance, so the nearest dealer confirms it.")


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


TOOLS = [get_model_details, compare_models]
