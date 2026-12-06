"""Graceful ending: anything else? -> was your issue resolved? -> goodbye -> the call ends.

The caller's answer is stored with the call transcript ("Issue resolved" column), so the share
of calls where callers say their issue was resolved can be tracked over time.
Enforced in code: the call cannot be ended while a booking or a change is waiting for the
caller's yes. The session ends the call only after the goodbye has been spoken.
"""

from __future__ import annotations

import time

from livekit.agents import RunContext, function_tool

from . import results as R
from .base import CallState

NAME = "wrap_up"
INSTRUCTIONS = """
Ending the call: after a request is complete (booking confirmed, change done, question answered,
hand-off logged), ask "Is there anything else I can help you with?". If the customer says no,
that's all, or thanks, ask ONE short question: "Was your query resolved today?". As soon as they
answer (yes, no or partly), call end_call in that same turn with their answer, even when it is
no; the result tells you what to say. Then say a warm one-sentence goodbye. If the customer
says goodbye before you could ask, ask the resolved question once; if they don't answer, call
end_call with not_answered. After an emergency or urgent hand-off never ask "anything else" or the resolved question: just tell them to
stay safe. Never end the call on your own while they still need something.
"""

RESOLVED = {"yes", "no", "partly", "not_answered"}


@function_tool
async def end_call(context: RunContext[CallState], resolved: str) -> str:
    """End the call politely, after asking whether the customer's query was resolved.

    Args:
        resolved: the customer's answer to "Was your query resolved today?": yes | no | partly | not_answered
    """
    s = context.userdata
    if s.pending or s.pending_change:
        return R.text("PENDING", R.VALIDATION_FAILURE,
                      "A booking or change is still waiting for the customer's yes. Ask about it before ending.")
    r = (resolved or "").strip().lower().replace(" ", "_")
    r = r if r in RESOLVED else ("yes" if r.startswith(("y", "haan", "ha")) else "no" if r.startswith(("n",)) else "not_answered")
    s.resolved = r
    s.end_requested_at = time.time()
    s.ended_by = "agent"
    await R.emit(s, {"card": "clear"})
    extra = (" Since it was not fully resolved, mention they can call 1800-102-1800 or ask for a human agent next time."
             if r in ("no", "partly") else "")
    return R.text("ENDING", R.SUCCESS, "Logged. Now say ONE warm goodbye sentence in the customer's language (thank them "
                  f"for calling Maruti Suzuki). Do not ask anything else.{extra} The call ends after you speak.")


TOOLS = [end_call]
