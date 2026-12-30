"""Tests for OrderVoice — all pass on stdlib Python 3.9+ in mock mode.

Runnable two ways:
    python3 -m pytest tests/
    python3 tests/test_ordervoice.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from decimal import Decimal

# Make the repo root importable when run directly.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ordervoice import __version__
from ordervoice.agent import OrderAgent
from ordervoice.config import load_config
from ordervoice.engine import MockEngine
from ordervoice.menu import Menu
from ordervoice.order import Order
from ordervoice.store import load_orders, save_order


def _config():
    return load_config("does-not-exist.json")


def _menu():
    cfg = _config()
    return Menu.from_config(cfg["menu"])


class TestVersion(unittest.TestCase):
    def test_version_string(self):
        self.assertEqual(__version__, "0.1.0")


class TestMenuMatching(unittest.TestCase):
    def setUp(self):
        self.menu = _menu()

    def test_single_item_default_quantity(self):
        lines = self.menu.match_lines("I'd like a margherita pizza")
        self.assertEqual(len(lines), 1)
        item, qty = lines[0]
        self.assertEqual(item.id, "pizza_margherita")
        self.assertEqual(qty, 1)

    def test_digit_quantity(self):
        lines = self.menu.match_lines("2 cokes please")
        self.assertEqual(lines[0][0].id, "coke")
        self.assertEqual(lines[0][1], 2)

    def test_word_quantity(self):
        lines = self.menu.match_lines("three buffalo wings")
        self.assertEqual(lines[0][0].id, "wings")
        self.assertEqual(lines[0][1], 3)

    def test_multiple_items_in_order(self):
        lines = self.menu.match_lines(
            "two margherita pizzas and a garlic bread")
        ids = [it.id for it, _ in lines]
        self.assertEqual(ids, ["pizza_margherita", "garlic_bread"])
        self.assertEqual(lines[0][1], 2)
        self.assertEqual(lines[1][1], 1)

    def test_longest_alias_wins(self):
        # "garlic bread" must not be split into a bare "bread".
        lines = self.menu.match_lines("one garlic bread")
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0][0].id, "garlic_bread")

    def test_caesar_salad_not_double_counted(self):
        # "caesar salad" and alias "salad" overlap; count once.
        lines = self.menu.match_lines("a caesar salad")
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0][0].id, "caesar_salad")

    def test_couple_of(self):
        lines = self.menu.match_lines("a couple of cokes")
        self.assertEqual(lines[0][1], 2)

    def test_unknown_item_ignored(self):
        self.assertEqual(self.menu.match_lines("a unicorn burger"), [])


class TestOrderMoney(unittest.TestCase):
    def setUp(self):
        self.menu = _menu()

    def test_line_and_subtotal_exact(self):
        order = Order()
        order.add(self.menu.get("pizza_margherita"), 2)  # 12.50 * 2
        order.add(self.menu.get("garlic_bread"), 1)       # 5.00
        self.assertEqual(order.subtotal(), Decimal("30.00"))
        self.assertEqual(order.item_count(), 3)

    def test_merge_same_item(self):
        order = Order()
        order.add(self.menu.get("coke"), 1)
        order.add(self.menu.get("coke"), 2)
        self.assertEqual(len(order.lines), 1)
        self.assertEqual(order.lines[0].quantity, 3)

    def test_modified_line_kept_separate(self):
        order = Order()
        order.add(self.menu.get("coke"), 1)
        order.add(self.menu.get("coke"), 1, ["no ice"])
        self.assertEqual(len(order.lines), 2)

    def test_tax_and_total(self):
        order = Order(tax_rate=Decimal("0.10"))
        order.add(self.menu.get("pizza_pepperoni"), 1)  # 14.00
        self.assertEqual(order.subtotal(), Decimal("14.00"))
        self.assertEqual(order.tax(), Decimal("1.40"))
        self.assertEqual(order.total(), Decimal("15.40"))

    def test_tax_rounds_half_up(self):
        order = Order(tax_rate=Decimal("0.0825"))
        order.add(self.menu.get("coke"), 1)  # 2.50 -> tax 0.20625 -> 0.21
        self.assertEqual(order.tax(), Decimal("0.21"))

    def test_to_dict_is_json_serializable(self):
        order = Order()
        order.add(self.menu.get("coke"), 2, ["no ice"])
        data = order.to_dict()
        text = json.dumps(data)  # must not raise
        self.assertIn("coke", text)
        self.assertEqual(data["lines"][0]["line_total"], "5.00")


class TestExtraction(unittest.TestCase):
    def setUp(self):
        self.menu = _menu()
        self.engine = MockEngine(_config(), self.menu)

    def _order(self, text, order=None):
        order = order or Order()
        self.engine.extract(order, text)
        return order

    def test_order_type_pickup(self):
        self.assertEqual(self._order("I'd like a coke for pickup").order_type, "pickup")

    def test_order_type_delivery(self):
        self.assertEqual(self._order("can you deliver a pepperoni pizza").order_type, "delivery")

    def test_order_type_dine_in(self):
        self.assertEqual(self._order("a table for two, dine in").order_type, "dine_in")

    def test_modifier_attaches_to_line(self):
        order = self._order("a coke with no ice")
        self.assertEqual(order.lines[0].modifiers, ["no ice"])

    def test_name_extraction(self):
        self.assertEqual(self._order("it's under Priya").customer_name, "Priya")

    def test_ready_time_single_phrase(self):
        order = self._order("ready around 7pm please")
        self.assertEqual(order.ready_time, "around 7pm")

    def test_done_only_counts_with_items(self):
        empty = self._order("that's everything")
        self.assertFalse(empty.done_adding)
        order = Order()
        self.engine.extract(order, "a coke")
        self.engine.extract(order, "that's everything")
        self.assertTrue(order.done_adding)


class TestAgentFlow(unittest.TestCase):
    def test_full_demo_flow_terminates_and_totals(self):
        config = _config()
        menu = Menu.from_config(config["menu"])
        agent = OrderAgent(config, MockEngine(config, menu), menu,
                           Order(tax_rate=Decimal(str(config["tax_rate"]))))
        agent.greeting()
        for line in [
            "Hi! Can I get two margherita pizzas and a garlic bread, for pickup?",
            "Yeah, add a caesar salad and a coke with no ice.",
            "That's everything, thanks.",
            "It's under Priya. Around 7pm is great.",
        ]:
            agent.respond(line)
        order = agent.result()
        self.assertTrue(agent.is_done())
        self.assertEqual(order.order_type, "pickup")
        self.assertEqual(order.customer_name, "Priya")
        # 2*12.50 + 5.00 + 8.50 + 2.50 = 41.00
        self.assertEqual(order.subtotal(), Decimal("41.00"))
        self.assertEqual(order.item_count(), 5)

    def test_agent_not_done_until_name_given(self):
        config = _config()
        menu = Menu.from_config(config["menu"])
        agent = OrderAgent(config, MockEngine(config, menu), menu, Order())
        agent.greeting()
        agent.respond("a coke for pickup, that's it")
        self.assertFalse(agent.is_done())  # still needs a name


class TestStore(unittest.TestCase):
    def test_save_and_load_roundtrip(self):
        menu = _menu()
        order = Order()
        order.add(menu.get("coke"), 2)
        with tempfile.TemporaryDirectory() as d:
            path, ticket_id = save_order(order, base_dir=d)
            self.assertTrue(os.path.exists(path))
            records = load_orders(d)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["id"], ticket_id)
            self.assertEqual(records[0]["total"], "5.00")

    def test_load_missing_is_empty(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(load_orders(d), [])

    def test_corrupt_line_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "orders.jsonl")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("not json\n")
                fh.write(json.dumps({"id": "order_x", "total": "9.00"}) + "\n")
            records = load_orders(d)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["id"], "order_x")


if __name__ == "__main__":
    unittest.main(verbosity=2)
