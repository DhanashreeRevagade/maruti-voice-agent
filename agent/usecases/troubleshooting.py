"""Five common, safe-to-self-check issues. Safety issues never get DIY steps.

The safety check runs in code on the customer's own description, so the model
cannot talk its way into giving brake or airbag advice.
"""

import re

from livekit.agents import RunContext, function_tool

from . import results as R
from .base import CallState

NAME = "troubleshooting"
INSTRUCTIONS = """
Troubleshooting: call get_troubleshooting_steps with the issue and the customer's own words.
Give at most 2 steps at a time, then check if it helped. If steps don't fix it, offer a
service booking. If the tool says URGENT_BREAKDOWN, roadside help comes first, not a booking. If the tool says SAFETY, do not give any advice: tell the customer to stop
driving if it is safe to do so, and call transfer_to_human with priority high.
"""

# English, Hindi (Devanagari) and romanised Hindi words that signal a safety issue.
SAFETY_PATTERNS = [
    r"brake", r"braking", r"ब्रेक", r"airbag", r"एयरबैग", r"steering", r"स्टीयरिंग",
    r"warning light", r"red light", r"engine light", r"check engine", r"dashboard light",
    r"light (is )?(on|blinking|flashing)", r"बत्ती", r"लाइट जल", r"smoke", r"धुआ", r"dhua",
    r"fire", r"आग", r"\baag\b", r"burning smell", r"जलने की", r"fuel leak", r"petrol leak",
    r"leak", r"accident", r"एक्सीडेंट", r"crash", r"seat ?belt", r"tyre burst", r"tire burst",
    r"वार्निंग",
]

# Urgent breakdown = the car is stuck NOW. Different from routine service: roadside help first.
URGENT_PATTERNS = [
    r"stuck", r"stranded", r"broke down", r"broken down", r"breakdown", r"on the (highway|road)",
    r"middle of the (road|highway)", r"need (a )?tow", r"towing", r"tow truck", r"can'?t move",
    r"रास्ते में", r"बीच रास्ते", r"फंस", r"हाईवे", r"highway pe", r"rasta?e? mein", r"bich rast",
]

ISSUES = {
    "wont_start": [
        "Make sure the gear is in neutral (or P for automatic) and press the clutch or brake fully while starting.",
        "If the dashboard lights are dim or there is a clicking sound, the battery is likely weak. A jump-start usually helps.",
        "For keyless cars, the key battery may be low: hold the key fob right against the start button and press it.",
        "If it still won't start, don't keep cranking for long, it drains the battery. Book a service or call roadside help on 1800-102-1800.",
    ],
    "ac_not_cooling": [
        "Check the AC button light is on, the fan is not on the lowest speed, and the temperature is set to the coolest.",
        "Switch to recirculation mode so the AC cools cabin air instead of hot outside air.",
        "A clogged cabin air filter weakens airflow; it is usually replaced during service.",
        "If air is still warm after 10 minutes of driving, the gas may be low. Book a repair / inspection.",
    ],
    "low_mileage": [
        "Check tyre pressure; under-inflated tyres reduce mileage. The right pressure is on a sticker on the driver's door frame.",
        "Smooth driving helps a lot: avoid sudden acceleration and keep a steady speed.",
        "Remove extra weight from the boot and avoid long idling.",
        "If mileage dropped suddenly, an overdue service, dirty air filter or spark plugs may be the cause. Book a periodic service.",
    ],
    "bluetooth_infotainment": [
        "Turn your phone's Bluetooth off and on, then select the car again.",
        "Delete the car from your phone's Bluetooth list and the phone from the car's list, then pair again.",
        "Restart the infotainment screen by switching the car off, opening and closing the driver's door, and starting again.",
        "If it still fails, a software update at the workshop usually fixes it. Book a repair / inspection.",
    ],
    "overheating": [
        "If the temperature gauge is high, pull over safely and switch off the engine. Do not open the radiator cap while it is hot.",
        "After it cools for at least 30 minutes, check the coolant level in the coolant tank and top up only to the marked line.",
        "Do not continue driving if it overheats again. Call roadside help on 1800-102-1800 or book a repair / inspection.",
    ],
}


# "Does the Celerio come with 6 airbags?" is a product question, not an emergency.
FEATURE_QUESTION = re.compile(
    r"how many|kitne|kitni|कितने|does (the )?[\w ]{0,20}(have|come|get)|comes? with|standard|feature|"
    r"variant|ncap|safety rating|is there|available|milta|मिलता|मिलते", re.I)
PROBLEM_WORDS = re.compile(
    r"not (work|open|deploy)|didn'?t|did not|doesn'?t work|fail|soft|noise|sound|light|warning|problem|issue|"
    r"kharab|nahi|नहीं|खराब|accident|crash|deploy|stuck|jam|leak|smoke|fire|smell|while driving|chalate", re.I)


def is_safety_issue(text: str) -> bool:
    t = text.lower()
    if not any(re.search(p, t) for p in SAFETY_PATTERNS):
        return False
    return not (FEATURE_QUESTION.search(t) and not PROBLEM_WORDS.search(t))


def is_urgent_breakdown(text: str) -> bool:
    t = text.lower()
    return any(re.search(p, t) for p in URGENT_PATTERNS)


@function_tool
async def get_troubleshooting_steps(
    context: RunContext[CallState], issue: str, customer_words: str
) -> str:
    """Self-check steps for a common car problem.

    Args:
        issue: one of wont_start, ac_not_cooling, low_mileage, bluetooth_infotainment, overheating, other
        customer_words: the customer's own description of the problem, as said
    """
    st = context.userdata
    if is_safety_issue(customer_words) or is_safety_issue(issue):
        await R.emit(st, {"card": "safety", "status": R.SUCCESS, "source": R.SRC_GUIDE,
                          "title": "This may be a safety issue",
                          "items": ["Stop driving as soon as it is safe.", "Do not try to fix it yourself.",
                                    "A specialist will call you back. Roadside help: 1800-102-1800."]})
        return R.text(
            "SAFETY", R.SUCCESS,
            "This may be a safety issue. Give NO repair advice. Tell the customer to stop "
            "driving if it is safe, and call transfer_to_human with priority high.",
        )
    if is_urgent_breakdown(customer_words):
        await R.emit(st, {"card": "safety", "status": R.SUCCESS, "source": R.SRC_GUIDE,
                          "title": "Car stuck on the road",
                          "items": ["Move to a safe spot and switch on hazard lights.",
                                    "Call Maruti roadside assistance: 1800-102-1800.",
                                    "A specialist will follow up with you."]})
        return R.text(
            "URGENT_BREAKDOWN", R.SUCCESS,
            "The car is stuck now, so skip routine steps. Tell the customer to move "
            "to a safe spot with hazard lights on, and to call Maruti roadside assistance on "
            "1800-102-1800 for towing or on-site help. Then call transfer_to_human with priority "
            "high so a specialist follows up. Do not offer a service booking until they are safe.",
        )
    key = issue.strip().lower()
    steps = ISSUES.get(key)
    if not steps:
        return R.text(
            "NOT_COVERED", R.NO_RESULTS,
            "This issue is not in the approved self-help list. Give no repair steps of your own. "
            "Offer a repair / inspection service booking or a human agent.",
        )
    await R.emit(st, {"card": "steps", "status": R.SUCCESS, "source": R.SRC_GUIDE,
                      "title": "Safe checks: " + key.replace("_", " "), "items": steps})
    return R.text("STEPS", R.SUCCESS, "Give 1-2 at a time, only these steps:\n"
                  + "\n".join(f"{i+1}. {s}" for i, s in enumerate(steps)))


TOOLS = [get_troubleshooting_steps]
