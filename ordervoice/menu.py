"""Menu model and natural-language item matching.

The :class:`Menu` holds the items a restaurant sells, each with a stable id,
a display name, a :class:`~decimal.Decimal` price, and a list of aliases the
caller might actually say ("coke", "cola"). Prices are ``Decimal`` so money is
exact — never a binary float.

Matching is pure stdlib (regex) and deterministic. :meth:`Menu.match_lines`
turns a sentence like "two margherita pizzas and a garlic bread" into ordered
``(item, quantity)`` pairs, longest alias first so "margherita pizza" is not
mis-split into a bare "pizza".
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

# Spelled-out quantities a caller might say. "couple" handled separately.
WORD_NUMBERS: Dict[str, int] = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "couple": 2, "pair": 2, "dozen": 12, "half": 1,
}


@dataclass
class MenuItem:
    """A single sellable item."""

    id: str
    name: str
    price: Decimal
    aliases: List[str] = field(default_factory=list)
    category: str = "food"

    def price_display(self) -> str:
        return f"${self.price:.2f}"

    def match_terms(self) -> List[str]:
        """All lowercase strings that should match this item, longest first."""
        terms = {self.name.lower()}
        terms.update(a.lower() for a in self.aliases)
        return sorted(terms, key=len, reverse=True)


class Menu:
    """A restaurant's menu, with natural-language lookup."""

    def __init__(self, items: List[MenuItem]) -> None:
        self.items = list(items)
        self._by_id: Dict[str, MenuItem] = {it.id: it for it in self.items}

    # -- construction ----------------------------------------------------

    @classmethod
    def from_config(cls, rows: List[dict]) -> "Menu":
        """Build a menu from a list of plain dicts (e.g. loaded from JSON).

        Each row needs ``id``, ``name`` and ``price``; ``aliases`` and
        ``category`` are optional. ``price`` is coerced to :class:`Decimal`
        via ``str`` so "9.5" and 9.5 both become an exact ``9.50``.
        """
        items: List[MenuItem] = []
        for row in rows:
            items.append(
                MenuItem(
                    id=str(row["id"]),
                    name=str(row["name"]),
                    price=Decimal(str(row["price"])),
                    aliases=[str(a) for a in row.get("aliases", [])],
                    category=str(row.get("category", "food")),
                )
            )
        return cls(items)

    # -- lookup ----------------------------------------------------------

    def get(self, item_id: str) -> Optional[MenuItem]:
        return self._by_id.get(item_id)

    def _term_index(self) -> List[Tuple[str, MenuItem]]:
        """(term, item) pairs across the whole menu, longest term first.

        Sorting by length descending means a multi-word alias is tried before
        any shorter alias it contains, so "garlic bread" claims its span
        before a bare "bread" ever could.
        """
        pairs: List[Tuple[str, MenuItem]] = []
        for item in self.items:
            for term in item.match_terms():
                pairs.append((term, item))
        pairs.sort(key=lambda p: len(p[0]), reverse=True)
        return pairs

    def match_lines(self, text: str) -> List[Tuple[MenuItem, int]]:
        """Extract ordered ``(item, quantity)`` pairs from a sentence.

        Each matched span is claimed so overlapping aliases cannot
        double-count the same words. The quantity is read from the token
        immediately before the item ("two margherita pizzas" -> 2); with no
        explicit number the quantity defaults to 1. Results are returned in
        the order the items appear in the sentence.
        """
        low = text.lower()
        claimed: List[Tuple[int, int]] = []  # (start, end) spans already used
        found: List[Tuple[int, MenuItem, int]] = []  # (start, item, qty)

        def overlaps(start: int, end: int) -> bool:
            return any(not (end <= s or start >= e) for s, e in claimed)

        for term, item in self._term_index():
            # Match the term as whole words, tolerating a trailing plural "s".
            pattern = r"\b" + re.escape(term) + r"s?\b"
            for m in re.finditer(pattern, low):
                start, end = m.start(), m.end()
                if overlaps(start, end):
                    continue
                claimed.append((start, end))
                qty = _quantity_before(low, start)
                found.append((start, item, qty))

        found.sort(key=lambda f: f[0])
        return [(item, qty) for _, item, qty in found]


def _quantity_before(low: str, start: int) -> int:
    """Read the quantity stated immediately before position ``start``.

    Handles a leading digit ("2 cokes") or a spelled-out number
    ("two cokes", "a coke"). "a couple of" and "half a dozen" collapse to
    their value. Returns 1 when nothing quantity-like precedes the item.
    """
    prefix = low[:start].rstrip()

    # Digit, e.g. "2" or "12".
    m = re.search(r"(\d{1,3})\s*$", prefix)
    if m:
        value = int(m.group(1))
        return value if value > 0 else 1

    # Spelled-out, optionally "a couple of" / "half a dozen".
    m = re.search(
        r"\b(half a dozen|a couple of|couple of|a pair of|"
        r"a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|"
        r"twelve|couple|pair|dozen)\s*$",
        prefix,
    )
    if not m:
        return 1
    phrase = m.group(1)
    if phrase in ("half a dozen",):
        return 6
    if phrase in ("a couple of", "couple of", "a pair of"):
        return 2
    return WORD_NUMBERS.get(phrase, 1)
