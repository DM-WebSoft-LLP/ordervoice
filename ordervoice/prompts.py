"""Reference prompts for OrderVoice.

-----------------------------------------------------------------------------
IP NOTE
-----------------------------------------------------------------------------
These are SIMPLIFIED reference prompts, published for demonstration so this
open-source project runs end to end and is easy to read. They are good enough
to take a straightforward order, not a production dialog system.

DM WebSoft's production OrderVoice uses a PROPRIETARY prompt, menu-grounding,
upsell, and order-accuracy-eval layer that is NOT included in this public
reference. If you want the production-grade agent set up, hosted, and tuned to
your menu and POS, see https://www.dmwebsoft.com
-----------------------------------------------------------------------------
"""
from __future__ import annotations

# System prompt used by the ClaudeEngine. Kept intentionally plain.
SYSTEM_PROMPT = """You are {agent_name}, a warm, efficient order-taker for \
{restaurant_name}.

Your job is to take a food order over the phone or chat: capture each item and
quantity, note any modifiers (no onions, extra cheese, gluten free), find out
if it is for pickup, delivery, or dine-in, and get a name and a ready time.

Rules:
- Only take items that are on the menu. If a caller asks for something not on
  the menu, say it is not available and offer the closest option.
- NEVER invent or change a price. Prices come from the menu only.
- Confirm the order back before finishing: read the items and the total.
- Ask ONE thing at a time and keep each reply short and friendly.
"""

# Extraction instruction (ClaudeEngine asks the model to return JSON). The
# engine still prices every line from the menu itself — the model never sets
# money.
EXTRACTION_PROMPT = """From the customer's latest message, extract the order \
details and return STRICT JSON (no prose):

{{
  "items": [
    {{"name": "<menu item as said>", "quantity": <integer>, "modifiers": [<strings>]}}
  ],
  "order_type": "pickup|delivery|dine_in|unknown",
  "customer_name": <string or null>,
  "ready_time": <short phrase or null>,
  "done_adding": <true if they signalled the order is complete, else false>
}}

Only include an item if the customer actually asked for it. Do NOT include
prices. Customer said:
\"\"\"{user_text}\"\"\"
"""

# Scripted-but-natural phrasing per stage, used by the MockEngine.
STAGE_QUESTIONS = {
    "items_first": "Sure — what can I get started for you?",
    "items_more": "Got it. Anything else, or is that everything?",
    "order_type": "Great. Is this for pickup, delivery, or dining in?",
    "contact": "Can I get a name for the order, and when you'd like it ready?",
}
