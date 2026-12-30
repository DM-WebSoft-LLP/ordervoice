"""Dialog engines for OrderVoice.

An ``Engine`` does two things:
  * ``extract(order, user_text)`` - update the order from what the caller said.
  * ``phrase(stage, order, config)`` - produce the agent's next line.

``MockEngine`` is pure stdlib (regex + keyword matching over the menu),
deterministic, and needs no network or API key. ``ClaudeEngine`` uses
Anthropic's API when the SDK and a key are available, and otherwise falls back
to the mock. In every case prices come from the menu, never from the model.
"""
from __future__ import annotations

import os
import re
from typing import List, Optional

from ordervoice import prompts
from ordervoice.menu import Menu
from ordervoice.order import Order

# Model id used by ClaudeEngine when available.
CLAUDE_MODEL = "claude-sonnet-5-5"

# Modifier phrases the mock recognises and attaches to the current line.
_MODIFIER_PATTERNS = [
    r"no ice",
    r"extra ice",
    r"no onions?",
    r"no cheese",
    r"extra cheese",
    r"no pickles?",
    r"gluten[\s-]?free",
    r"dairy[\s-]?free",
    r"well[\s-]?done",
    r"on the side",
    r"extra spicy",
    r"mild",
    r"spicy",
    r"no sauce",
    r"extra sauce",
    r"cut in half",
]

_DONE_PATTERNS = [
    r"that'?s (?:all|it|everything|the lot)",
    r"that'?ll be all",
    r"that is all",
    r"nothing else",
    r"no(?:,| that'?s)? (?:that'?s )?it",
    r"\bi'?m done\b",
    r"all good",
    r"that should do it",
]


class Engine:
    """Interface for dialog engines."""

    name = "engine"

    def __init__(self, config: Optional[dict] = None, menu: Optional[Menu] = None) -> None:
        self.config = config or {}
        self.menu = menu or Menu([])

    def extract(self, order: Order, user_text: str) -> None:
        raise NotImplementedError

    def phrase(self, stage: str, order: Order, config: dict) -> str:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# MockEngine
# ---------------------------------------------------------------------------


class MockEngine(Engine):
    """Deterministic, stdlib-only engine. Good for demos, tests, and offline."""

    name = "MockEngine"

    # -- extraction ------------------------------------------------------

    def extract(self, order: Order, user_text: str) -> None:
        text = user_text.strip()
        low = text.lower()

        added = self._extract_items(order, text)
        self._extract_modifiers(order, low, added)
        self._extract_order_type(order, low)
        self._extract_name(order, text, low)
        self._extract_ready_time(order, low)
        self._extract_done(order, low)

    def _extract_items(self, order: Order, text: str) -> List:
        added = []
        for item, qty in self.menu.match_lines(text):
            added.append(order.add(item, qty))
        return added

    def _extract_modifiers(self, order: Order, low: str, added: List) -> None:
        mods = []
        for pattern in _MODIFIER_PATTERNS:
            m = re.search(r"\b" + pattern + r"\b", low)
            if m:
                mods.append(_normalise_modifier(m.group(0)))
        if not mods:
            return
        # Attach to the most relevant line: the last one touched this turn if
        # any, otherwise the last line on the order. If the order is still
        # empty, stash the modifier as an order note so it is never lost.
        target = added[-1] if added else order.last_line()
        if target is None:
            order.notes.extend(m for m in mods if m not in order.notes)
            return
        for mod in mods:
            if mod not in target.modifiers:
                target.modifiers.append(mod)

    def _extract_order_type(self, order: Order, low: str) -> None:
        if order.order_type != "unknown":
            return
        if re.search(r"\b(deliver(?:y|ed)?|drop(?:ped)? off|to my (?:place|address|house))\b", low):
            order.order_type = "delivery"
        elif re.search(r"\b(pick[\s-]?up|pick(?:ing)? it up|collect|takeaway|take[\s-]?out|to go)\b", low):
            order.order_type = "pickup"
        elif re.search(r"\b(dine[\s-]?in|dining in|eat[\s-]?in|eat here|table for|sit down)\b", low):
            order.order_type = "dine_in"

    def _extract_name(self, order: Order, text: str, low: str) -> None:
        if order.customer_name:
            return
        m = re.search(
            r"\b(?i:under the name|under|name'?s|my name is|it'?s|its|this is|for|call me)\s+"
            r"([A-Z][a-z]+(?:\s[A-Z][a-z]+)?)",
            text,
        )
        if m:
            candidate = m.group(1).strip()
            if candidate.lower() not in (
                "pickup", "delivery", "here", "now", "later", "about", "around",
            ):
                order.customer_name = candidate

    def _extract_ready_time(self, order: Order, low: str) -> None:
        if order.ready_time:
            return
        # A ready time is one phrase; take the first pattern that matches so
        # "around 7pm" isn't reported as "around 7pm, 7pm".
        for pattern in [
            r"in (?:about )?\d+\s?(?:min(?:ute)?s?|hours?)",
            r"this (?:evening|morning|afternoon)",
            r"tonight",
            r"tomorrow(?: morning| afternoon| evening)?",
            r"(?:at|around|by|after|before)\s+\d{1,2}(?::\d{2})?\s?(?:[ap]\.?m\.?)?",
            r"\d{1,2}(?::\d{2})?\s?[ap]\.?m\.?",
            r"\d{1,2}\s?o'?clock",
            r"asap|right away|as soon as possible",
            r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
        ]:
            m = re.search(pattern, low)
            if m:
                order.ready_time = m.group(0).strip()
                return

    def _extract_done(self, order: Order, low: str) -> None:
        if order.done_adding:
            return
        if order.is_empty():
            # "that's it" before anything is ordered is not a completion.
            return
        for pattern in _DONE_PATTERNS:
            if re.search(pattern, low):
                order.done_adding = True
                return

    # -- phrasing --------------------------------------------------------

    def phrase(self, stage: str, order: Order, config: dict) -> str:
        if stage == "items":
            if order.is_empty():
                return prompts.STAGE_QUESTIONS["items_first"]
            return prompts.STAGE_QUESTIONS["items_more"]
        if stage == "order_type":
            return prompts.STAGE_QUESTIONS["order_type"]
        if stage == "contact":
            return prompts.STAGE_QUESTIONS["contact"]
        return "Anything else I can help with?"


def _normalise_modifier(raw: str) -> str:
    text = raw.strip().lower()
    text = re.sub(r"gluten[\s-]?free", "gluten-free", text)
    text = re.sub(r"dairy[\s-]?free", "dairy-free", text)
    text = re.sub(r"well[\s-]?done", "well done", text)
    return text


# ---------------------------------------------------------------------------
# ClaudeEngine (guarded import)
# ---------------------------------------------------------------------------


class ClaudeEngine(Engine):
    """Uses Anthropic's API. Falls back to the mock if the SDK/key is missing.

    Even with the live model, every price and line total is computed by the
    menu in :mod:`ordervoice.order`; the model only identifies items and
    intent, never money.
    """

    name = "ClaudeEngine"

    def __init__(self, config: Optional[dict] = None, menu: Optional[Menu] = None) -> None:
        super().__init__(config, menu)
        self._fallback = MockEngine(config, menu)
        self._client = None
        try:
            import anthropic  # noqa: F401  (guarded, lazy)

            self._client = anthropic.Anthropic()
        except Exception as exc:  # pragma: no cover - needs real SDK/key
            print(f"[engine] Anthropic SDK unavailable ({exc}); using mock extraction.")
            self._client = None

    def extract(self, order: Order, user_text: str) -> None:
        # Always run the deterministic extractor first so we never regress and
        # so pricing stays menu-grounded.
        self._fallback.extract(order, user_text)
        if self._client is None:
            return
        try:  # pragma: no cover - requires live API
            import json as _json

            msg = self._client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=500,
                messages=[{
                    "role": "user",
                    "content": prompts.EXTRACTION_PROMPT.format(user_text=user_text),
                }],
            )
            data = _json.loads(msg.content[0].text)
            # Only fill scalar intent fields the mock may have missed; items
            # stay as the menu-grounded mock parsed them.
            for key in ("order_type", "customer_name", "ready_time"):
                value = data.get(key)
                if value and value != "unknown" and not getattr(order, key, None):
                    setattr(order, key, value)
            if data.get("done_adding") and not order.is_empty():
                order.done_adding = True
        except Exception as exc:  # pragma: no cover
            print(f"[engine] Claude extraction failed ({exc}); kept mock result.")

    def phrase(self, stage: str, order: Order, config: dict) -> str:
        if self._client is None:
            return self._fallback.phrase(stage, order, config)
        try:  # pragma: no cover - requires live API
            system = prompts.SYSTEM_PROMPT.format(
                agent_name=config.get("agent_name", "Max"),
                restaurant_name=config.get("restaurant_name", "Bella Napoli"),
            )
            known = order.to_json(indent=None)
            msg = self._client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=120,
                system=system,
                messages=[{
                    "role": "user",
                    "content": (
                        f"Order so far: {known}. Ask the single best next line "
                        f"for stage '{stage}'. One short line only."
                    ),
                }],
            )
            return msg.content[0].text.strip()
        except Exception as exc:  # pragma: no cover
            print(f"[engine] Claude phrasing failed ({exc}); using mock line.")
            return self._fallback.phrase(stage, order, config)


# ---------------------------------------------------------------------------
# Selection
# ---------------------------------------------------------------------------


def get_engine(
    config: Optional[dict] = None,
    menu: Optional[Menu] = None,
    prefer: Optional[str] = None,
) -> Engine:
    """Return the best available engine and print which one is active.

    Uses :class:`ClaudeEngine` only when ``ANTHROPIC_API_KEY`` is set AND the
    ``anthropic`` SDK imports. Otherwise returns :class:`MockEngine`.
    """
    config = config or {}
    if prefer == "mock":
        print("[engine] Using MockEngine (forced, stdlib-only, zero API calls).")
        return MockEngine(config, menu)

    has_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    has_sdk = False
    try:
        import anthropic  # noqa: F401
        has_sdk = True
    except Exception:
        has_sdk = False

    if has_key and has_sdk:
        engine = ClaudeEngine(config, menu)
        if engine._client is not None:
            print(f"[engine] Using ClaudeEngine (model {CLAUDE_MODEL}).")
            return engine
        print("[engine] Falling back to MockEngine.")
        return MockEngine(config, menu)

    reason = []
    if not has_key:
        reason.append("no ANTHROPIC_API_KEY")
    if not has_sdk:
        reason.append("anthropic SDK not installed")
    print(f"[engine] Using MockEngine ({', '.join(reason)}).")
    return MockEngine(config, menu)
