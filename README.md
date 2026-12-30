# OrderVoice

> A free AI Pod by DMAI — the AI studio at DM WebSoft.

**The free AI phone/chat order-taker for restaurants — takes the order, confirms
it, totals it, and prints a ticket.**

OrderVoice has a natural back-and-forth with a customer, captures each item and
quantity (with modifiers like "no ice" or "extra cheese"), works out whether
it's pickup, delivery, or dine-in, gets a name and a ready time, then hands the
kitchen a clean, correctly-priced **order ticket**. It is free and
self-hostable. It runs end to end with **zero API keys** in a deterministic mock
mode, and uses Claude for understanding when you add a key.

**Every price comes from your menu, never from the model** — the one rule that
keeps an AI order-taker honest.

---

## 10-second quickstart (no keys, no dependencies)

You need Python 3.9+ — nothing else.

```bash
python3 -m ordervoice demo
```

That runs a full order in your terminal with a realistic customer and prints the
resulting ticket. No API keys, no `pip install`, no network.

Other commands:

```bash
python3 -m ordervoice chat       # you type as the customer; the agent takes the order
python3 -m ordervoice menu       # print the loaded menu
python3 -m ordervoice tickets    # list the tickets captured so far
python3 -m ordervoice --version
python3 tests/test_ordervoice.py # run the test suite (stdlib only)
```

---

## Watch it work

This is the real, captured output of `python3 -m ordervoice demo`
(see [`demos/sample-output/`](demos/sample-output/)):

```
================================================================
  OrderVoice demo  —  Bella Napoli
  Engine: MockEngine (deterministic, zero API keys)
================================================================

  Agent  | Thanks for calling Bella Napoli, this is Max. What can I get started for you?

  Caller | Hi! Can I get two margherita pizzas and a garlic bread, for pickup?

  Agent  | Got it. Anything else, or is that everything?

  Caller | Yeah, add a caesar salad and a coke with no ice.

  Agent  | Got it. Anything else, or is that everything?

  Caller | That's everything, thanks.

  Agent  | Can I get a name for the order, and when you'd like it ready?

  Caller | It's under Priya. Around 7pm is great.

  Agent  | Perfect, Priya — that's 5 item(s) for a total of $41.00. We'll have it ready around 7pm. Thanks for your order!
```

And the ticket it produces:

```
  Order Ticket
  ------------
  Type      : PICKUP
  Name      : Priya
  Ready     : around 7pm

  2x Margherita Pizza                   25.00
  1x Garlic Bread                        5.00
  1x Caesar Salad                        8.50
  1x Coke (no ice)                       2.50

  Subtotal                              41.00
  TOTAL                                 41.00
```

Each order is also saved as POS-ready JSON
([`demos/sample-output/sample-order.json`](demos/sample-output/sample-order.json)):

```json
{
  "order_type": "pickup",
  "customer_name": "Priya",
  "ready_time": "around 7pm",
  "lines": [
    {"item_id": "pizza_margherita", "name": "Margherita Pizza", "quantity": 2, "unit_price": "12.50", "line_total": "25.00"},
    {"item_id": "coke", "name": "Coke", "quantity": 1, "unit_price": "2.50", "modifiers": ["no ice"], "line_total": "2.50"}
  ],
  "item_count": 5,
  "subtotal": "41.00",
  "total": "41.00"
}
```

---

## Why the prices are trustworthy

Money is computed with Python's `Decimal` (not binary floats) and rounded to
cents with `ROUND_HALF_UP`, so the total is exact. The language model — when you
enable it — only decides *which* menu items and *how many*. Every unit price,
line total, tax, and grand total is calculated from your `Menu`. The model
cannot invent, discount, or round a price.

---

## Configure it (your menu, your brand)

Defaults ship for a sample "Bella Napoli" pizzeria. Override them with an
`ordervoice.config.json` in your working directory (copy
[`examples/ordervoice.config.example.json`](examples/ordervoice.config.example.json))
or with environment variables (`ORDERVOICE_RESTAURANT_NAME`,
`ORDERVOICE_AGENT_NAME`, `ORDERVOICE_TAX_RATE`).

```json
{
  "restaurant_name": "Your Restaurant",
  "agent_name": "Max",
  "tax_rate": "0.08",
  "menu": [
    {"id": "pizza_margherita", "name": "Margherita Pizza", "price": "12.50", "aliases": ["margherita"], "category": "pizza"},
    {"id": "coke", "name": "Coke", "price": "2.50", "aliases": ["coke", "cola"], "category": "drinks"}
  ]
}
```

`aliases` are the words a customer actually says. `tax_rate` is applied to the
subtotal (leave it `"0.00"` to show plain food prices).

---

## Turn on Claude (optional)

Add `ANTHROPIC_API_KEY` and `pip install anthropic` to switch understanding from
the stdlib mock to Claude. OrderVoice prints which engine is active at startup
and always falls back to the mock if the key or SDK is missing. Even with Claude
on, pricing stays grounded in your menu — the model never sets money.

---

## Features

| Capability | In this free reference | Roadmap |
| --- | --- | --- |
| **Take an order** through a natural conversation | ✅ | Upsell & combo suggestions |
| **Parse** items, quantities, and modifiers | ✅ | Per-item options (size, toppings) |
| **Decimal-exact** subtotal, tax, and total | ✅ | Per-item tax categories, tips |
| **Pickup / delivery / dine-in** detection | ✅ | Delivery address + fee |
| **POS-ready JSON** per order (`tickets/<id>.json` + `orders.jsonl`) | ✅ | Native POS integrations (Square, Toast, Clover) |
| Understanding | MockEngine (stdlib) or Claude | Voice (ASR/TTS) for a real phone line |
| Language | English | Multi-language |

---

## What it does / does NOT do

**It does:**
- Take a food order in a natural, staged conversation.
- Price it exactly from your menu and produce a clean ticket + JSON.
- Detect pickup / delivery / dine-in, a name, and a ready time.
- Run free, self-hosted, with zero keys in mock mode.

**It does NOT:**
- Put itself on a real phone line out of the box (that's the voice layer on the
  roadmap). Today it's terminal/chat and a clean integration point.
- Ship the production menu-grounding, upsell, and order-accuracy-eval layer.
  That is **proprietary to DM WebSoft** and intentionally not part of this public
  reference. The prompts here (`ordervoice/prompts.py`) are simplified on purpose.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for how the pieces fit.

---

## Don't want to self-host?

**DM WebSoft will set it up, host it, and customize it to your restaurant** —
your menu, your POS, your voice line, your brand. See
**[dmwebsoft.com](https://www.dmwebsoft.com)**.

📞 **Talk to us:** ✉️ [bhargav@dmwebsoft.com](mailto:bhargav@dmwebsoft.com)  ·  💬 WhatsApp [+91 97128 00450](https://wa.me/919712800450)  ·  🌐 [dmwebsoft.com](https://www.dmwebsoft.com)

---

Built by DMAI — the AI studio at DM WebSoft.
