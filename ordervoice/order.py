"""Order model, money math, and the printable ticket.

An :class:`Order` is the structured output of an order-taking conversation:
line items with quantities and modifiers, the order type (pickup / delivery /
dine-in), the customer name and a ready time. Money is computed with
:class:`~decimal.Decimal` and rounded to cents with ``ROUND_HALF_UP``, so the
total a caller hears is exactly what the kitchen's till will show.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional

from ordervoice.menu import MenuItem

CENTS = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    """Round a Decimal to whole cents (banker-safe ROUND_HALF_UP)."""
    return value.quantize(CENTS, rounding=ROUND_HALF_UP)


@dataclass
class OrderLine:
    """One line on the ticket: an item, a quantity, and free-text modifiers."""

    item: MenuItem
    quantity: int = 1
    modifiers: List[str] = field(default_factory=list)

    def line_total(self) -> Decimal:
        return money(self.item.price * self.quantity)

    def describe(self) -> str:
        mods = f" ({', '.join(self.modifiers)})" if self.modifiers else ""
        return f"{self.quantity}x {self.item.name}{mods}"


@dataclass
class Order:
    """A food order captured turn by turn during a call or chat."""

    lines: List[OrderLine] = field(default_factory=list)
    order_type: str = "unknown"  # pickup | delivery | dine_in | unknown
    customer_name: Optional[str] = None
    ready_time: Optional[str] = None
    phone: Optional[str] = None
    tax_rate: Decimal = Decimal("0.00")
    notes: List[str] = field(default_factory=list)
    done_adding: bool = False

    # -- building the order ---------------------------------------------

    def add(self, item: MenuItem, quantity: int = 1,
            modifiers: Optional[List[str]] = None) -> OrderLine:
        """Add an item, merging into an existing identical, un-modified line.

        A second "two cokes" after a first bumps the quantity rather than
        creating a duplicate line — but a line with modifiers ("no ice") is
        kept separate, since those are not interchangeable.
        """
        modifiers = list(modifiers or [])
        if not modifiers:
            for line in self.lines:
                if line.item.id == item.id and not line.modifiers:
                    line.quantity += quantity
                    return line
        line = OrderLine(item=item, quantity=quantity, modifiers=modifiers)
        self.lines.append(line)
        return line

    def last_line(self) -> Optional[OrderLine]:
        return self.lines[-1] if self.lines else None

    def item_count(self) -> int:
        """Total number of individual items across all lines."""
        return sum(line.quantity for line in self.lines)

    def is_empty(self) -> bool:
        return not self.lines

    # -- money -----------------------------------------------------------

    def subtotal(self) -> Decimal:
        total = Decimal("0.00")
        for line in self.lines:
            total += line.line_total()
        return money(total)

    def tax(self) -> Decimal:
        return money(self.subtotal() * self.tax_rate)

    def total(self) -> Decimal:
        return money(self.subtotal() + self.tax())

    # -- serialization ---------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "order_type": self.order_type,
            "customer_name": self.customer_name,
            "ready_time": self.ready_time,
            "phone": self.phone,
            "lines": [
                {
                    "item_id": line.item.id,
                    "name": line.item.name,
                    "quantity": line.quantity,
                    "unit_price": f"{line.item.price:.2f}",
                    "modifiers": list(line.modifiers),
                    "line_total": f"{line.line_total():.2f}",
                }
                for line in self.lines
            ],
            "item_count": self.item_count(),
            "subtotal": f"{self.subtotal():.2f}",
            "tax_rate": f"{self.tax_rate:.4f}",
            "tax": f"{self.tax():.2f}",
            "total": f"{self.total():.2f}",
            "notes": list(self.notes),
        }

    def to_json(self, indent: Optional[int] = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    # -- ticket ----------------------------------------------------------

    def ticket(self) -> str:
        """A human-readable kitchen/customer ticket."""
        type_label = {
            "pickup": "PICKUP",
            "delivery": "DELIVERY",
            "dine_in": "DINE-IN",
            "unknown": "ORDER",
        }.get(self.order_type, "ORDER")

        lines = [
            "  Order Ticket",
            "  ------------",
            f"  Type      : {type_label}",
            f"  Name      : {self.customer_name or '—'}",
            f"  Ready     : {self.ready_time or '—'}",
            "",
        ]
        if self.is_empty():
            lines.append("  (no items)")
        else:
            for line in self.lines:
                lines.append(
                    f"  {line.describe():<34} {line.line_total():>8.2f}"
                )
        lines.append("")
        lines.append(f"  {'Subtotal':<34} {self.subtotal():>8.2f}")
        if self.tax_rate > 0:
            pct = (self.tax_rate * 100).quantize(Decimal("0.0"))
            lines.append(f"  {'Tax (' + f'{pct}%' + ')':<34} {self.tax():>8.2f}")
        lines.append(f"  {'TOTAL':<34} {self.total():>8.2f}")
        if self.notes:
            lines.append("")
            lines.append(f"  Notes: {'; '.join(self.notes)}")
        return "\n".join(lines)
