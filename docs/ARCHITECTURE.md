# OrderVoice architecture

OrderVoice is deliberately small and layered so you can read the whole thing in
one sitting. Everything below the engine is pure stdlib and deterministic.

```
            ┌────────────────────────────────────────────┐
  caller →  │  OrderAgent  (agent.py)                     │
  turn      │  staged machine: items → order_type →       │
            │  contact → wrap-up                          │
            └───────────────┬─────────────────────────────┘
                            │ each turn
            ┌───────────────▼─────────────────────────────┐
            │  Engine  (engine.py)                         │
            │   MockEngine   — regex + menu matching       │
            │   ClaudeEngine — Anthropic, falls back       │
            └───────┬───────────────────────┬─────────────┘
                    │ parses items          │ phrases next line
            ┌───────▼───────┐       ┌────────▼───────────┐
            │  Menu         │       │  prompts.py        │
            │  (menu.py)    │       │  (reference only)  │
            └───────┬───────┘       └────────────────────┘
                    │ item + qty
            ┌───────▼─────────────────────────────────────┐
            │  Order  (order.py)                           │
            │  line items, Decimal money, ticket + JSON    │
            └───────┬─────────────────────────────────────┘
                    │ on completion
            ┌───────▼─────────────────────────────────────┐
            │  store.py  — tickets/<id>.json + orders.jsonl│
            └─────────────────────────────────────────────┘
```

## Design choices

- **Money is `Decimal`, never float.** `order.py` computes every line total,
  subtotal, tax, and grand total with `decimal.Decimal` and rounds to cents
  with `ROUND_HALF_UP`. The number the caller hears is exactly what the till
  will ring up.

- **The model never sets a price.** Even the `ClaudeEngine` only identifies
  *which* menu items and *how many*; all pricing comes from the `Menu`. This is
  the one rule that keeps an LLM order-taker honest.

- **Menu matching is longest-alias-first.** `Menu.match_lines` claims the
  longest matching alias first and marks its span as used, so "garlic bread"
  is never mis-split into a bare "bread", and "caesar salad" is not
  double-counted via its "salad" alias.

- **The agent is a deterministic stage machine.** Stages whose information is
  already present are skipped, so a caller who says "two pizzas for pickup,
  name's Priya" in one breath is handled without re-asking.

- **Mock first, Claude optional.** `MockEngine` needs no network and no key, so
  the demo, tests, and CI all run offline. `ClaudeEngine` runs the mock first
  (so pricing stays menu-grounded) and only layers the model on top.

## Files

| File | Responsibility |
| --- | --- |
| `ordervoice/menu.py` | Menu + MenuItem, NL item/quantity matching |
| `ordervoice/order.py` | Order + OrderLine, Decimal money, ticket + JSON |
| `ordervoice/engine.py` | MockEngine, guarded ClaudeEngine, selection |
| `ordervoice/agent.py` | Staged order-taking conversation |
| `ordervoice/config.py` | Defaults + sample menu + env overrides |
| `ordervoice/store.py` | Persist tickets as JSON + append-only JSONL |
| `ordervoice/prompts.py` | Simplified reference prompts (IP note inside) |
| `ordervoice/cli.py` | `demo`, `chat`, `menu`, `tickets`, `--version` |
