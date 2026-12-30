"""The order-taking agent: a deterministic stage machine.

The agent drives a conversation through stages (greeting -> items ->
order_type -> contact -> wrap-up). Each caller turn is fed to an
:class:`~ordervoice.engine.Engine` which updates the :class:`~ordervoice.order.Order`
and phrases the next line. Stages whose information is already present are
skipped, so a caller who says everything in one breath is handled gracefully.
"""
from __future__ import annotations

from decimal import Decimal
from typing import List, Optional, Tuple

from ordervoice.engine import Engine, MockEngine
from ordervoice.menu import Menu
from ordervoice.order import Order

# Order of the stages after the greeting.
STAGES = ["items", "order_type", "contact"]


class OrderAgent:
    def __init__(
        self,
        config: dict,
        engine: Optional[Engine] = None,
        menu: Optional[Menu] = None,
        order: Optional[Order] = None,
    ) -> None:
        self.config = config
        self.menu = menu or Menu.from_config(config.get("menu", []))
        self.engine = engine or MockEngine(config, self.menu)
        self.order = order or Order(tax_rate=Decimal(str(config.get("tax_rate", "0.00"))))
        self.transcript: List[Tuple[str, str]] = []
        self._done = False
        self._greeted = False

    # -- stage completion checks ----------------------------------------

    def _answered(self, stage: str) -> bool:
        o = self.order
        if stage == "items":
            # Need at least one item AND a signal the caller is finished adding.
            return bool(o.lines) and o.done_adding
        if stage == "order_type":
            return o.order_type != "unknown"
        if stage == "contact":
            return bool(o.customer_name)
        return False

    def _next_stage(self) -> Optional[str]:
        for stage in STAGES:
            if not self._answered(stage):
                return stage
        return None

    # -- public API ------------------------------------------------------

    def greeting(self) -> str:
        self._greeted = True
        line = self.config.get(
            "greeting", "Thanks for calling. What can I get for you?"
        )
        text = line.format(
            agent_name=self.config.get("agent_name", "Max"),
            restaurant_name=self.config.get("restaurant_name", "Bella Napoli"),
        )
        self.transcript.append(("agent", text))
        return text

    def respond(self, user_text: str) -> str:
        """Record the caller turn, update the order, return the next line."""
        self.transcript.append(("caller", user_text))
        self.engine.extract(self.order, user_text)

        stage = self._next_stage()
        if stage is None:
            reply = self._wrap_up()
        else:
            reply = self.engine.phrase(stage, self.order, self.config)

        self.transcript.append(("agent", reply))
        return reply

    def _wrap_up(self) -> str:
        self._done = True
        closing = self.config.get(
            "closing",
            "Thanks {customer_name}, your total is ${total}. Ready {ready_time}.",
        )
        return closing.format(
            customer_name=self.order.customer_name or "there",
            ready_time=self.order.ready_time or "shortly",
            item_count=self.order.item_count(),
            total=f"{self.order.total():.2f}",
            restaurant_name=self.config.get("restaurant_name", "Bella Napoli"),
            agent_name=self.config.get("agent_name", "Max"),
        )

    def is_done(self) -> bool:
        return self._done

    def result(self) -> Order:
        return self.order
