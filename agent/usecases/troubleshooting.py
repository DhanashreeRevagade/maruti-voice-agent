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
service booking. If the tool says EMERGENCY, follow it exactly: safe steps and roadside help first, then ask for the mobile
number; call transfer_to_human only once you have a number, and never ask "anything else". If the tool says
WARNING, answer the issue first (get it inspected, avoid driving it) and then offer an urgent inspection
booking or a specialist callback; never jump straight to a human. If the tool says MILD, follow it: calm, one short
suggestion to get it checked soon; never say "do not drive" for it. If the caller needs the car urgently today (a hospital
visit, a flight), lead with roadside assistance 1800-102-1800 and same-day options before any pickup for a later day, and
never claim a workshop is nearer or closer without knowing where the caller is.
"""

# English, Hindi (Devanagari) and romanised Hindi words that signal a safety issue.
# "smells like burning", "burning smell", "smell of burning", "jalne ki smell/badbu", "जळण्याचा वास"
BURN_SMELL = (r"burn(t|ing)\b.{0,25}(smell|odou?r|stink)|(smell|odou?r|stink)\w*.{0,25}burn|jal(ne|ta|ti) (ki|ka|hui|hua)?.{0,12}(smell|badbu|bu|gandh)|"
              r"जल(ने|ता|ती|ा|ी)\b.{0,15}(बू|गंध|स्मेल|smell)|जळ(ण्याचा|के|ल्याचा).{0,10}वास|जलने की (बू|गंध)")

SAFETY_PATTERNS = [
    r"brake", r"braking", r"ब्रेक", r"airbag", r"एयरबैग", r"steering", r"स्टीयरिंग",
    r"warning light", r"red light", r"engine light", r"check engine", r"dashboard light",
    r"light (is )?(on|blinking|flashing)", r"बत्ती", r"लाइट जल", r"smoke", r"धुआ", r"dhua",
    r"fire", r"आग", r"\baag\b", r"burning smell", r"जलने की", r"fuel leak", r"petrol leak",
    r"leak", r"accident", r"एक्सीडेंट", r"crash", r"seat ?belt", r"tyre burst", r"tire burst",
    r"वार्निंग", BURN_SMELL,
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


# "Dzire crash test rating" is a product question; "accident insurance" and bodywork are not emergencies.
CRASH_RATING = re.compile(r"crash[- ]?test(s|ed|ing)?|crash (safety )?rating|ncap|safety rating|क्रैश टेस्ट|क्रॅश टेस्ट|रेटिंग", re.I)
PAST_OR_ADMIN = re.compile(
    r"insurance|claim|bumper|\bdents?\b|scratch|body ?work|paint|compensation|last (week|month|year)|yesterday|"
    r"(years?|months?|weeks?|days?) ago|पिछले|बीमा|इंश्योरेंस|डेंट|खरोंच|कल हुआ|गेल्या|विमा", re.I)
EMERGENCY_RX = re.compile(
    r"(brakes?|ब्रेक).{0,40}(not (working|stopping|responding)|fail|gone|stopped working|नहीं (लग|काम)|रुक नहीं|नाही)|"
    r"no brakes?|pedal (goes|went|is) (down )?to the floor|steering.{0,25}(lock|stuck|jam|not (work|turn))|"
    r"smoke|धुआ|dhua|\bfire\b|\bflames?\b|आग|\baag\b|burning smell|जलने की|" + BURN_SMELL + r"|fuel leak|petrol leak|"
    r"(just|abhi|now) (had|met with|got (in|into)) (an? )?accident|accident (just|abhi) (hua|happened)|अभी.{0,10}एक्सीडेंट|"
    r"airbags? (deployed|opened|went off)", re.I)


# Squeaky brakes alone are usually worn pads: a check soon, not "stop driving". Serious signs are not mild.
BRAKE_SQUEAK = re.compile(r"squeak|squeal|screech|creak|चीं|चर्र|किर्र|आवाज़? (आ|कर)|आवाज येत", re.I)
SERIOUS_BRAKE = re.compile(r"grind|spongy|soft|sink|floor|pull(s|ing)? (to|left|right)|vibrat|warning|light|smoke|smell|"
                           r"not (stop|work|respond)|longer|दूर तक|नहीं (रुक|लग)|नाही|लाइट|बत्ती|ग्राइंड", re.I)
# The caller needs the car soon (hospital, today, right now): roadside help and same-day options come first.
URGENT_NEED = re.compile(
    r"hospital|हॉस्पिटल|हॉस्पिटलला|रुग्णालय|दवाखान|अस्पताल|urgent|emergency|right now|\basap\b|immediately|"
    r"\babhi\b|अभी|आत्ता|तुरंत|लगेच|today|this (morning|afternoon|evening)|आज|आजच|\baaj\b|दुपारी|दोपहर|"
    r"airport|flight|exam|wedding|interview", re.I)


def safety_level(text: str) -> str:
    """emergency (unsafe right now) | warning (a possible safety fault) | question (a product,
    insurance or past-event question) | none. Decided in code on the caller's own words."""
    t = CRASH_RATING.sub(" ", text.lower())
    if is_urgent_breakdown(t):
        return "emergency"
    if not any(re.search(p, t) for p in SAFETY_PATTERNS):
        return "none"
    if EMERGENCY_RX.search(t):
        return "emergency"
    if re.search(r"brake|braking|ब्रेक", t) and BRAKE_SQUEAK.search(t) and not SERIOUS_BRAKE.search(t):
        return "mild"
    if re.search(r"accident|एक्सीडेंट|crash", t) and PAST_OR_ADMIN.search(t):
        return "question"
    if FEATURE_QUESTION.search(t) and not PROBLEM_WORDS.search(t):
        return "question"
    return "warning"


def is_safety_issue(text: str) -> bool:
    return safety_level(text) in ("emergency", "warning")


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
    rank = {"none": 0, "question": 0, "mild": 0.5, "warning": 1, "emergency": 2}
    level = max(safety_level(customer_words), safety_level(issue), key=lambda x: rank[x])
    if level == "emergency":
        st.emergency = True
        await R.emit(st, {"card": "safety", "status": R.SUCCESS, "source": R.SRC_GUIDE,
                          "title": "Stop driving and stay safe",
                          "items": ["Pull over where it is safe and switch on the hazard lights.",
                                    "If there is smoke or fire, get everyone out and well away from the car.",
                                    "Do not try to fix it yourself.",
                                    "Maruti roadside assistance: 1800-102-1800."]})
        return R.text(
            "EMERGENCY", R.SUCCESS,
            "This is urgent. Give NO repair advice. In two short sentences: do not keep driving, pull over where it "
            "is safe and switch on the hazard lights; if there is smoke or fire, get out and away from the car; call "
            "Maruti roadside assistance on 1800-102-1800. Then ask for the caller's mobile number so a specialist can "
            "call them. Do NOT say a call is arranged until transfer_to_human has succeeded. Do NOT ask 'anything else'.",
        )
    if level == "mild":
        return R.text(
            "MILD", R.SUCCESS,
            "Squeaky brakes are usually worn pads or dust and not an emergency. In one or two calm sentences: it is "
            "worth getting the brakes checked soon, and offer an inspection booking. Say to stop driving and call roadside "
            "assistance on 1800-102-1800 ONLY if there is grinding, a soft or sinking pedal, the car pulling to one side, "
            "longer stopping distance or a brake warning light. If the caller says they need the car every day, accept that: "
            "do NOT repeat the advice not to drive; say to keep the drive gentle and book the check soon.",
        )
    if level == "warning":
        await R.emit(st, {"card": "safety", "status": R.SUCCESS, "source": R.SRC_GUIDE,
                          "title": "Get this checked before driving further",
                          "items": ["Avoid driving it, especially on highways, until it is inspected.",
                                    "Do not try to fix it yourself.",
                                    "Urgent inspection booking or a specialist call is available.",
                                    "If the car is not safe to drive: roadside assistance 1800-102-1800."]})
        return R.text(
            "WARNING", R.SUCCESS,
            "First answer what they described: this can be a safety fault such as the brake feel or a warning light, "
            "and it should be inspected before it is driven further; avoid driving it, especially on highways, until "
            "then. Do not diagnose and give no repair steps. Then offer, in one sentence, either an urgent "
            "repair / inspection booking at a workshop (use the service booking tools) or a specialist callback "
            "(ask for their mobile number first). Mention roadside assistance 1800-102-1800 if the car is not safe to drive.",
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
    recent = " ".join([customer_words] + list(getattr(st, "said", [])[-3:]))
    urgent = ("\n\nTHE CALLER NEEDS THE CAR SOON (urgent need today). Lead with this, before anything else: offer "
              "roadside assistance on 1800-102-1800 right now, and mention same-day options. Do NOT offer a pickup for a "
              "later day as the first step, and never say one workshop is nearer or closer (you do not know where they are)."
              ) if key == "wont_start" or URGENT_NEED.search(recent) else ""
    return R.text("STEPS", R.SUCCESS, "Give 1-2 at a time, only these steps:\n"
                  + "\n".join(f"{i+1}. {s}" for i, s in enumerate(steps)) + urgent)


TOOLS = [get_troubleshooting_steps]
