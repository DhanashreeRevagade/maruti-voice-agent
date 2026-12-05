from livekit.agents import RunContext, function_tool

from .base import CallState

NAME = "faq"
INSTRUCTIONS = """
FAQs: for any factual question about Maruti (warranty, service schedule, costs, contact
numbers, Arena vs Nexa, locations), call search_faq first and answer only from what it
returns. If it returns nothing relevant, say you don't have that information and offer
the toll-free number 1800-102-1800. Never guess prices, dates or policies. If a detail (a price, mileage, a feature for one
variant, availability) is not in the result, say the dealer will confirm it.
"""


@function_tool
async def search_faq(context: RunContext[CallState], question_in_english: str) -> str:
    """Search the Maruti knowledge base.

    Args:
        question_in_english: the customer's question, translated to short English.
    """
    hits = context.userdata.kb.search(question_in_english)
    if not hits:
        return "NO_MATCH. Tell the customer you don't have that information."
    return "\n\n".join(f"Q: {h.question}\nA: {h.answer}" for h in hits)


TOOLS = [search_faq]
