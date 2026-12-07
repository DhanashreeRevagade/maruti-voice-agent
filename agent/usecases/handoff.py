from datetime import datetime

from livekit.agents import RunContext, function_tool

from . import results as R
from .base import CallState
from .slots import IST, norm_phone

NAME = "handoff"
INSTRUCTIONS = """
Human handoff: call transfer_to_human for safety issues, complaints, cancellations or
reschedules, anything outside your tools, or when the customer asks for a person. For cancellations,
complaints and requests for a person, ask for their name and mobile number first. For safety
issues and a stuck car, give the safe guidance first (get_troubleshooting_steps), ask for the mobile number,
and call this only with a number. The tool refuses to log a callback without a number unless the caller
declined to give one; never promise a call before it says LOGGED.
"""


@function_tool
async def transfer_to_human(
    context: RunContext[CallState],
    reason: str,
    priority: str = "normal",
    customer_name: str = "",
    mobile_number: str = "",
    caller_declined_number: bool = False,
) -> str:
    """Request a call back from a human support agent.

    Args:
        reason: short summary of why, always written in English whatever language the caller spoke
        priority: high for safety issues, otherwise normal
        customer_name: if known
        mobile_number: the caller's 10-digit number, as they said it; never guess or reuse another one
        caller_declined_number: true only if the caller clearly refused to give a number
    """
    from .troubleshooting import is_safety_issue, is_urgent_breakdown

    s = context.userdata
    # Priority comes from the caller's own words, not from what the model chose
    urgent = is_safety_issue(s.last_user_text) or is_urgent_breakdown(s.last_user_text)
    if urgent:
        priority = "high"
    if s.handoff_done:
        return R.text("ALREADY_REQUESTED", R.SUCCESS, "A human callback is already logged for this call.")
    from .slots import clean

    phone = norm_phone(clean(mobile_number)) or ""
    if not phone and s.customer_phone and not s.phone_invalid_pending:
        phone = s.customer_phone  # given earlier in this call
    declined = str(caller_declined_number).strip().lower() in ("true", "yes", "1")
    if not phone and not declined:
        s.handoff_wait = True
        return R.text("NEED_PHONE", R.VALIDATION_FAILURE,
                      "No callback is logged yet. Ask for the caller's 10-digit mobile number so a specialist can call "
                      "them (if the number they said was not valid, say so and ask again). Do not say a call is arranged.")
    try:
        await s.store.save_handoff(
            {
                "call_id": s.call_id,
                "reason": reason[:300],
                "priority": "high" if priority.lower() == "high" else "normal",
                "name": customer_name[:80],
                "phone": phone,
                "requested_at": datetime.now(IST).isoformat(timespec="seconds"),
            }
        )
    except Exception:  # noqa: BLE001
        await R.emit(s, {"card": "result", "status": R.SERVICE_UNAVAILABLE, "source": "Support system",
                         "title": "Could not log the callback", "fields": [["Please call", "1800-102-1800"]]})
        return R.text("SAVE_FAILED", R.SERVICE_UNAVAILABLE,
                      "The callback could not be logged. Ask them to call 1800-102-1800 directly.")
    s.handoff_done = True
    s.handoff_wait = False
    s.emergency = s.emergency or urgent
    if s.notify:
        await s.notify({"type": "handoff", "priority": "high" if priority.lower() == "high" else "normal"})
    when = "within 15 minutes" if priority.lower() == "high" else "within 2 working hours"
    extra = "" if phone else " Since we don't have their number, also give them 1800-102-1800."
    roadside = (
        " This may be urgent: tell the customer to stop driving if it is safe, switch on hazard lights, "
        "and call Maruti roadside assistance on 1800-102-1800 right away."
        if urgent else ""
    ) + (" Do NOT ask 'is there anything else'; tell them to stay safe and that help is on the way." if urgent else "")
    return R.text("LOGGED", R.SUCCESS, f"Tell the customer a support specialist will call back {when}.{roadside}{extra}")


TOOLS = [transfer_to_human]
