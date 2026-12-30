"""Command-line interface for OrderVoice.

Subcommands: demo, chat, menu, tickets, plus --version.
Everything runs on bare stdlib Python 3.9+ with zero API keys.
"""
from __future__ import annotations

import argparse
import sys
from decimal import Decimal

from ordervoice import __version__
from ordervoice.agent import OrderAgent
from ordervoice.config import load_config
from ordervoice.engine import MockEngine, get_engine
from ordervoice.menu import Menu
from ordervoice.order import Order
from ordervoice.store import load_orders, save_order

# A realistic, deterministic pickup order for the `demo` command.
DEMO_SCRIPT = [
    "Hi! Can I get two margherita pizzas and a garlic bread, for pickup?",
    "Yeah, add a caesar salad and a coke with no ice.",
    "That's everything, thanks.",
    "It's under Priya. Around 7pm is great.",
]

_RULE = "=" * 64


def _print_turn(speaker: str, text: str) -> None:
    label = "Agent " if speaker == "agent" else "Caller"
    print(f"  {label} | {text}")
    print()


def _build(config):
    menu = Menu.from_config(config.get("menu", []))
    order = Order(tax_rate=Decimal(str(config.get("tax_rate", "0.00"))))
    return menu, order


def cmd_demo(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    menu, order = _build(config)
    engine = MockEngine(config, menu)
    print(_RULE)
    print(f"  OrderVoice demo  —  {config['restaurant_name']}")
    print(f"  Engine: {engine.name} (deterministic, zero API keys)")
    print(_RULE)
    print()

    agent = OrderAgent(config, engine, menu, order)
    _print_turn("agent", agent.greeting())

    for caller_line in DEMO_SCRIPT:
        _print_turn("caller", caller_line)
        reply = agent.respond(caller_line)
        _print_turn("agent", reply)
        if agent.is_done():
            break

    order = agent.result()
    print(_RULE)
    print(order.ticket())
    print(_RULE)
    print()

    ticket_path, ticket_id = save_order(order, base_dir=args.tickets_dir)
    print(f"  Ticket {ticket_id} saved to {ticket_path}")
    print(f"  Appended to {args.tickets_dir}/orders.jsonl")
    return 0


def cmd_chat(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    menu, order = _build(config)
    engine = get_engine(config, menu)
    agent = OrderAgent(config, engine, menu, order)

    print()
    print("OrderVoice interactive order. Type as the customer would speak.")
    print("(Ctrl-C or an empty line to end early.)")
    print()

    print(f"Agent  > {agent.greeting()}")
    try:
        while not agent.is_done():
            try:
                user_text = input("You    > ").strip()
            except EOFError:
                break
            if not user_text:
                break
            reply = agent.respond(user_text)
            print(f"Agent  > {reply}")
    except KeyboardInterrupt:
        print("\n(ended)")

    order = agent.result()
    print()
    print(order.ticket())
    ticket_path, ticket_id = save_order(order, base_dir=args.tickets_dir)
    print()
    print(f"Saved ticket {ticket_id} to {ticket_path}")
    return 0


def cmd_menu(args: argparse.Namespace) -> int:
    """Print the loaded menu grouped by category."""
    config = load_config(args.config)
    menu = Menu.from_config(config.get("menu", []))
    print(_RULE)
    print(f"  {config['restaurant_name']} — Menu ({len(menu.items)} items)")
    print(_RULE)
    print()
    current = None
    for item in menu.items:
        if item.category != current:
            current = item.category
            print(f"  {current.upper()}")
        print(f"    {item.name:<28} {item.price_display():>8}")
    print()
    print(_RULE)
    return 0


def cmd_tickets(args: argparse.Namespace) -> int:
    """List saved tickets for the day."""
    records = load_orders(args.tickets_dir)
    print(_RULE)
    print(f"  OrderVoice tickets  —  {len(records)} saved order(s)")
    print(_RULE)
    print()
    if not records:
        print(f"  No tickets found in {args.tickets_dir}/orders.jsonl yet.")
        print("  Run `python3 -m ordervoice demo` to capture one.")
        return 0
    for i, rec in enumerate(records, start=1):
        name = rec.get("customer_name") or "(no name)"
        otype = (rec.get("order_type") or "order").upper()
        total = rec.get("total", "0.00")
        count = rec.get("item_count", 0)
        when = rec.get("ready_time") or "—"
        print(f"  {i:>2}. {otype:<9} {name:<16} {count:>2} item(s)  "
              f"${total:>7}  (ready {when})")
    print()
    print(_RULE)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ordervoice",
        description="OrderVoice — a free AI phone/chat order-taker for "
                    "restaurants. A free AI Pod by DMAI (DM WebSoft).",
    )
    parser.add_argument(
        "--version", action="version", version=f"OrderVoice {__version__}"
    )
    parser.add_argument(
        "--config", default="ordervoice.config.json",
        help="Path to a config JSON file (optional).",
    )
    parser.add_argument(
        "--tickets-dir", default="tickets",
        help="Directory to save captured tickets (default: tickets/).",
    )

    sub = parser.add_subparsers(dest="command")

    p_demo = sub.add_parser("demo", help="Run a scripted order (no keys needed).")
    p_demo.set_defaults(func=cmd_demo)

    p_chat = sub.add_parser("chat", help="Take an order interactively; you type as the customer.")
    p_chat.set_defaults(func=cmd_chat)

    p_menu = sub.add_parser("menu", help="Print the loaded menu.")
    p_menu.set_defaults(func=cmd_menu)

    p_tickets = sub.add_parser("tickets", help="List saved tickets (no keys needed).")
    p_tickets.set_defaults(func=cmd_tickets)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        # Default to the demo so `python3 -m ordervoice` does something useful.
        return cmd_demo(args)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
