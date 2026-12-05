from datetime import datetime

from livekit.agents import RunContext, function_tool

from .base import CallState
from .slots import IST, norm_phone

NAME = "handoff"
INSTRUCTIONS = """
Human handoff: call transfer_to_human for safety issues, complaints, cancellations or
reschedules, anything outside your tools, or when the customer asks for a person. Ask for
their name and mobile number first if you don't have them (for safety issues, don't delay:
call it even without them).
"""


@function_tool
async def transfer_to_human(
    context: RunContext[CallState],
    reason: str,
    priority: str = "normal",
    customer_name: str = "",
    mobile_number: str = "",
) -> str:
    """Request a call back from a human support agent.

    Args:
        reason: short summary of why
        priority: high for safety issues, otherwise normal
        customer_name: if known
        mobile_number: if known, 10 digits
    """
    s = context.userdata
    if s.handoff_done:
        return "ALREADY_REQUESTED. A human callback is already logged for this call."
    phone = norm_phone(mobile_number) or ""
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
        return "SAVE_FAILED. Ask them to call 1800-102-1800 directly."
    s.handoff_done = True
    if s.notify:
        await s.notify({"type": "handoff", "priority": "high" if priority.lower() == "high" else "normal"})
    when = "within 15 minutes" if priority.lower() == "high" else "within 2 working hours"
    extra = "" if phone else " Since we don't have their number, also give them 1800-102-1800."
    return f"LOGGED. Tell the customer a support specialist will call back {when}.{extra}"


TOOLS = [transfer_to_human]
