"""Configuration loading for OrderVoice.

Defaults -> optional ``ordervoice.config.json`` -> environment overrides.
Pure stdlib so it loads with no third-party packages. The default config ships
a small sample pizzeria menu so the demo and tests run with zero setup.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

# A small, believable sample menu. Prices are strings so they parse to exact
# Decimals. Aliases are the words a caller might actually say.
DEFAULT_MENU = [
    {"id": "pizza_margherita", "name": "Margherita Pizza", "price": "12.50",
     "aliases": ["margherita", "margarita", "cheese pizza"], "category": "pizza"},
    {"id": "pizza_pepperoni", "name": "Pepperoni Pizza", "price": "14.00",
     "aliases": ["pepperoni", "pepperoni pizza"], "category": "pizza"},
    {"id": "pizza_veggie", "name": "Veggie Pizza", "price": "13.50",
     "aliases": ["veggie", "vegetable pizza", "veg pizza"], "category": "pizza"},
    {"id": "garlic_bread", "name": "Garlic Bread", "price": "5.00",
     "aliases": ["garlic bread", "garlic knots"], "category": "sides"},
    {"id": "caesar_salad", "name": "Caesar Salad", "price": "8.50",
     "aliases": ["caesar salad", "caesar", "salad"], "category": "sides"},
    {"id": "wings", "name": "Buffalo Wings", "price": "9.00",
     "aliases": ["wings", "buffalo wings", "chicken wings"], "category": "sides"},
    {"id": "coke", "name": "Coke", "price": "2.50",
     "aliases": ["coke", "cola", "coca cola"], "category": "drinks"},
    {"id": "sprite", "name": "Sprite", "price": "2.50",
     "aliases": ["sprite", "lemonade"], "category": "drinks"},
    {"id": "water", "name": "Bottled Water", "price": "1.50",
     "aliases": ["water", "bottled water"], "category": "drinks"},
    {"id": "tiramisu", "name": "Tiramisu", "price": "6.50",
     "aliases": ["tiramisu", "tira misu"], "category": "dessert"},
]

DEFAULTS: Dict[str, Any] = {
    "restaurant_name": "Bella Napoli",
    "agent_name": "Max",
    # Sales-tax rate applied to the subtotal. 0 by default so the headline
    # number is the plain food cost; set e.g. "0.08" for 8%.
    "tax_rate": "0.00",
    "greeting": (
        "Thanks for calling {restaurant_name}, this is {agent_name}. "
        "What can I get started for you?"
    ),
    "closing": (
        "Perfect, {customer_name} — that's {item_count} item(s) for a total of "
        "${total}. We'll have it ready {ready_time}. Thanks for your order!"
    ),
    "menu": DEFAULT_MENU,
}

# Map config keys to environment variable names for simple overrides.
_ENV_OVERRIDES = {
    "restaurant_name": "ORDERVOICE_RESTAURANT_NAME",
    "agent_name": "ORDERVOICE_AGENT_NAME",
    "tax_rate": "ORDERVOICE_TAX_RATE",
}

DEFAULT_CONFIG_PATH = "ordervoice.config.json"


def load_config(path: str = DEFAULT_CONFIG_PATH) -> Dict[str, Any]:
    """Load configuration, layering file and environment over the defaults."""
    config: Dict[str, Any] = dict(DEFAULTS)

    if path and os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                file_config = json.load(fh)
            if isinstance(file_config, dict):
                config.update(file_config)
        except (OSError, ValueError) as exc:  # pragma: no cover - defensive
            print(f"[config] Could not read {path}: {exc}. Using defaults.")

    for key, env_name in _ENV_OVERRIDES.items():
        env_value = os.environ.get(env_name)
        if env_value:
            config[key] = env_value

    return config
