"""Persist completed orders as JSON tickets and an append-only JSONL log."""
from __future__ import annotations

import json
import os
from datetime import datetime
from typing import List, Tuple

from ordervoice.order import Order

DEFAULT_DIR = "tickets"


def _ensure_dir(base_dir: str) -> None:
    os.makedirs(base_dir, exist_ok=True)


def new_ticket_id() -> str:
    return "order_" + datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:-3]


def save_order(
    order: Order,
    base_dir: str = DEFAULT_DIR,
    ticket_id: str = "",
) -> Tuple[str, str]:
    """Write ``tickets/<id>.json`` and append to ``tickets/orders.jsonl``.

    Returns ``(ticket_path, ticket_id)``.
    """
    _ensure_dir(base_dir)
    ticket_id = ticket_id or new_ticket_id()

    record = {"id": ticket_id, "captured_at": datetime.now().isoformat(timespec="seconds")}
    record.update(order.to_dict())

    ticket_path = os.path.join(base_dir, f"{ticket_id}.json")
    with open(ticket_path, "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=2)
        fh.write("\n")

    jsonl_path = os.path.join(base_dir, "orders.jsonl")
    with open(jsonl_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")

    return ticket_path, ticket_id


def load_orders(base_dir: str = DEFAULT_DIR) -> List[dict]:
    """Read the append-only ``orders.jsonl`` log into a list of records.

    A missing log is treated as "no orders yet" (returns ``[]``); blank or
    corrupt lines are skipped rather than raising, so one bad record never
    hides the rest of the day's tickets. Records are returned as plain dicts
    (already-priced ticket snapshots), newest last, in capture order.
    """
    jsonl_path = os.path.join(base_dir, "orders.jsonl")
    if not os.path.exists(jsonl_path):
        return []

    records: List[dict] = []
    with open(jsonl_path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict):
                records.append(record)
    return records
