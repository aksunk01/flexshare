"""Canonical mock restaurant/menu catalog, clearly simulated (source='mock').

Shared by the initial seed and by MockMenuProvider's TTL-triggered resync --
both just re-upsert this same fixed catalog, keyed by each restaurant's
`external_id` slug.

shortcut: fixed in-code catalog, not a real external source; swap for
GrubhubMenuProvider once live restaurant/menu retrieval is confirmed (see
NOTES.md and grubhub_menu_poc.py).

Most of CATALOG (see `_load_campus_menu_restaurants` below) is loaded,
programmatically and in full, from `campus_menus.json` in this directory --
a bundled copy of `flexshare_all_restaurant_menus.json` at the repo root,
which is the source of truth: real menus captured via screen recordings of
the actual Grubhub campus-ordering app for 9 UofL Student Activities Center
(2100 S Floyd St) dining locations. EVERY item/category/modifier group in
that file is included here, not a hand-picked subset -- see NOTES.md.
`is_available`/`source='mock'` are still this app's own dev-simulation
concepts (the recording didn't capture stock-outs), so a handful of items
are marked unavailable via `_UNAVAILABLE_OVERRIDES` below as simulated
examples.

`_MANUAL_RESTAURANTS` (Starbucks, Subway, The Ville Grill) are 3 additional
restaurants NOT covered by that file -- real Grubhub-API-sourced data (see
NOTES.md) kept alongside the 9 confirmed-on-campus ones.
"""

import json
import re
from pathlib import Path

_CAMPUS_MENUS_PATH = Path(__file__).resolve().parent / "campus_menus.json"

# This app's own dev-simulation flags: the source recording has no
# availability concept, so these are just illustrative "out of stock"
# examples, picked to give each restaurant at least one. Keyed by
# (restaurant name, item name).
_UNAVAILABLE_OVERRIDES = {
    ("Chick-fil-A - SAC", "Side Salad"),
    ("Einstein Bros. Bagels", "Avocado Toast"),
    ("Panda Express", "Chicken Egg Roll"),
    ("Global Eats", "Baked Potato"),
    ("Zen Sushi", "Seaweed Salad"),
    ("Eiffel Pizza", "6 Piece Boneless Buffalo Wings"),
    ("Freshens", "Pesto Chicken Flatbread"),
    ("Marketplace - Prime Grill", "Onion rings"),
    ("502 Eats", "The Classic"),
}

# Confirmed via mydininghub's "Accepted Here" where noted; flex_points +
# cardinal_cash is the default for everything else (unconfirmed).
_PAYMENT_METHOD_OVERRIDES = {
    "Chick-fil-A - SAC": ["flex_points", "meal_swipes", "cardinal_cash"],
    "Panda Express": ["cardinal_cash", "meal_swipes"],
}

_NAME_OVERRIDES = {
    "Chick-fil-A - SAC": "Chick-fil-A",
}

_LOCATION_OVERRIDES = {
    "Chick-fil-A - SAC": "Student Activities Center (SAC), 2100 S Floyd St",
}


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug


def _convert_modifier_group(group: dict) -> dict:
    options = group.get("options", [])
    max_select = group.get("max_selections")
    if max_select is None:
        max_select = len(options) if options else 1
    return {
        "name": group["name"],
        "is_required": bool(group.get("required")),
        "min_select": group.get("min_selections") or 0,
        "max_select": max_select,
        "options": [
            {"name": o["name"], "price_delta_cents": o["additional_price_cents"]}
            for o in options
        ],
    }


def _convert_item(restaurant_name: str, item: dict) -> dict:
    return {
        "name": item["name"],
        "description": item.get("description") or "",
        "price_cents": item["price_cents"],
        "is_available": (restaurant_name, item["name"]) not in _UNAVAILABLE_OVERRIDES,
        "customization_groups": [_convert_modifier_group(g) for g in item.get("modifier_groups", [])],
    }


def _load_campus_menu_restaurants() -> list[dict]:
    """Converts every restaurant/category/item/modifier in campus_menus.json
    into this module's restaurant-dict shape, in full -- no subsetting."""
    data = json.loads(_CAMPUS_MENUS_PATH.read_text())
    restaurants = []
    for entry in data["restaurants"]:
        info = entry["restaurant"]
        source_name = info["name"]

        items_by_category: dict[str, list[dict]] = {name: [] for name in entry["categories"]}
        for item in entry["items"]:
            primary_category = item["categories"][0]
            items_by_category.setdefault(primary_category, []).append(item)

        categories = [
            {"name": category_name, "items": [_convert_item(source_name, item) for item in items]}
            for category_name, items in items_by_category.items()
            if items
        ]

        restaurants.append({
            "external_id": _slugify(source_name),
            "name": _NAME_OVERRIDES.get(source_name, source_name),
            "image_url": None,
            "location": _LOCATION_OVERRIDES.get(source_name, info.get("address") or ""),
            "hours_text": "Hours vary by semester",
            "is_open": True,
            "payment_methods": _PAYMENT_METHOD_OVERRIDES.get(source_name, ["flex_points", "cardinal_cash"]),
            "categories": categories,
        })
    return restaurants


_MANUAL_RESTAURANTS = [
    {
        "external_id": "starbucks",
        "name": "Starbucks",
        "image_url": None,
        "location": "Ekstrom Library",
        "hours_text": "6:30am - 6pm, Mon-Fri",
        "is_open": False,
        "payment_methods": ["flex_points", "cardinal_cash"],
        # Items/prices/customizations below are real data pulled via
        # grubhub_menu_poc.py from a real "Starbucks" on Grubhub (id
        # 8332736, 3103 S 3rd St) -- confirmed live, but it's a standalone
        # Louisville location, not confirmed to be the actual on-campus
        # Ekstrom Library kiosk, so still treated as simulated for this
        # restaurant entry.
        "categories": [
            {
                "name": "Hot Coffee & Espresso",
                "items": [
                    {
                        "name": "Caramel Brulée Latte",
                        "description": "Our signature espresso, steamed milk and rich caramel brulée sauce finished with whipped cream and a supreme topping of even more caramel brulée bits.",
                        "price_cents": 725,
                        "is_available": True,
                        "customization_groups": [
                            {
                                "name": "Size",
                                "is_required": True,
                                "min_select": 1,
                                "max_select": 1,
                                "options": [
                                    {"name": "Short", "price_delta_cents": 0},
                                    {"name": "Tall", "price_delta_cents": 10},
                                    {"name": "Grande", "price_delta_cents": 70},
                                    {"name": "Venti", "price_delta_cents": 130},
                                ],
                            },
                        ],
                    },
                ],
            },
            {
                "name": "Bakery",
                "items": [
                    {
                        "name": "Sugar Plum Cheese Danish",
                        "description": "",
                        "price_cents": 555,
                        "is_available": True,
                        "customization_groups": [],
                    },
                ],
            },
            {
                "name": "Breakfast",
                "items": [
                    {
                        "name": "Bacon, Gouda & Egg Sandwich",
                        "description": "Applewood-smoked bacon, Parmesan cage-free egg frittata, and melted aged Gouda on an artisan roll.",
                        "price_cents": 675,
                        "is_available": True,
                        "customization_groups": [],
                    },
                ],
            },
        ],
    },
    {
        "external_id": "subway",
        "name": "Subway",
        "image_url": None,
        "location": "Belknap Campus",
        "hours_text": "8am - 8pm daily",
        "is_open": True,
        # Confirmed via mydininghub's "Accepted Here" for this location.
        "payment_methods": ["flex_points", "meal_swipes"],
        # Items/prices/customizations below are real data pulled via
        # grubhub_menu_poc.py from a real "SUBWAY®" on Grubhub (id 1111664,
        # 3020 S 3rd St) -- an actual brand match, not borrowed from
        # elsewhere, though still a standalone Louisville location rather
        # than confirmed to be the on-campus Belknap one.
        "categories": [
            {
                "name": "Subs",
                "items": [
                    {
                        "name": "Chicken & Bacon Ranch",
                        "description": "Tender Rotisserie-style chicken, Monterey cheddar cheese, bacon, Peppercorn Ranch, lettuce, tomatoes & onions on Artisan bread.",
                        "price_cents": 1149,
                        "is_available": True,
                        "customization_groups": [
                            {
                                "name": "Build",
                                "is_required": True,
                                "min_select": 1,
                                "max_select": 1,
                                "options": [
                                    {"name": "6 Inch Regular Sub", "price_delta_cents": 0},
                                    {"name": "Footlong Regular Sub", "price_delta_cents": 650},
                                ],
                            },
                        ],
                    },
                    {
                        "name": "Doritos® Chicken Nachos",
                        "description": "",
                        "price_cents": 699,
                        "is_available": True,
                        "customization_groups": [],
                    },
                ],
            },
        ],
    },
    {
        "external_id": "the-ville-grill",
        "name": "The Ville Grill",
        "image_url": None,
        "location": "Belknap Campus",
        "hours_text": "7am - 10pm daily",
        "is_open": True,
        "payment_methods": ["flex_points", "meal_swipes", "cardinal_cash"],
        # Items/prices/customizations below are real data pulled via
        # grubhub_menu_poc.py -- no exact "The Ville Grill" match exists on
        # Grubhub, so this borrows the closest real nearby restaurant's
        # actual menu: "Buffalo Wild Wings GO" (id 12033232, 3113 S 2nd St).
        "categories": [
            {
                "name": "Wings & Burgers",
                "items": [
                    {
                        "name": "Bone-In Wings",
                        "description": "Traditional, bone-in wings hand-spun in your choice of sauces and dry rubs.",
                        "price_cents": 1199,
                        "is_available": True,
                        "customization_groups": [
                            {
                                "name": "Pick One",
                                "is_required": True,
                                "min_select": 1,
                                "max_select": 1,
                                "options": [
                                    {"name": "6 Bone-In Wings", "price_delta_cents": 0},
                                    {"name": "10 Bone-In Wings", "price_delta_cents": 430},
                                    {"name": "15 Bone-In Wings", "price_delta_cents": 1130},
                                ],
                            },
                            {
                                "name": "Add Extra Dips",
                                "is_required": False,
                                "min_select": 0,
                                "max_select": 4,
                                "options": [
                                    {"name": "Add Ranch", "price_delta_cents": 99},
                                    {"name": "Add Bleu Cheese", "price_delta_cents": 99},
                                ],
                            },
                        ],
                    },
                    {
                        "name": "All-American Cheeseburger",
                        "description": "",
                        "price_cents": 1279,
                        "is_available": True,
                        "customization_groups": [],
                    },
                ],
            },
        ],
    },
]

CATALOG = _load_campus_menu_restaurants() + _MANUAL_RESTAURANTS


def upsert_restaurant(cur, restaurant: dict) -> str:
    """Upserts one restaurant and fully replaces its menu (categories/items/
    customizations cascade-delete and get re-inserted). Snapshot rows in
    request_items use ON DELETE SET NULL, so past requests are unaffected.
    Returns the restaurant's id.
    """
    cur.execute(
        """
        INSERT INTO restaurants (external_id, name, image_url, location, hours_text, is_open, payment_methods, source, last_synced_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, 'mock', now())
        ON CONFLICT (external_id) DO UPDATE SET
            name = EXCLUDED.name, image_url = EXCLUDED.image_url, location = EXCLUDED.location,
            hours_text = EXCLUDED.hours_text, is_open = EXCLUDED.is_open,
            payment_methods = EXCLUDED.payment_methods, last_synced_at = now()
        RETURNING id
        """,
        (
            restaurant["external_id"], restaurant["name"], restaurant["image_url"],
            restaurant["location"], restaurant["hours_text"], restaurant["is_open"],
            restaurant["payment_methods"],
        ),
    )
    restaurant_id = cur.fetchone()["id"]

    cur.execute("DELETE FROM menu_categories WHERE restaurant_id = %s", (restaurant_id,))

    for cat_order, category in enumerate(restaurant["categories"]):
        cur.execute(
            "INSERT INTO menu_categories (restaurant_id, name, sort_order) VALUES (%s, %s, %s) RETURNING id",
            (restaurant_id, category["name"], cat_order),
        )
        category_id = cur.fetchone()["id"]

        for item in category["items"]:
            cur.execute(
                """
                INSERT INTO menu_items (restaurant_id, category_id, name, description, price_cents, image_url, is_available, last_synced_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, now()) RETURNING id
                """,
                (
                    restaurant_id, category_id, item["name"], item["description"],
                    item["price_cents"], item.get("image_url"), item["is_available"],
                ),
            )
            item_id = cur.fetchone()["id"]

            for group_order, group in enumerate(item["customization_groups"]):
                cur.execute(
                    """
                    INSERT INTO menu_customization_groups (menu_item_id, name, is_required, min_select, max_select, sort_order)
                    VALUES (%s, %s, %s, %s, %s, %s) RETURNING id
                    """,
                    (
                        item_id, group["name"], group["is_required"],
                        group["min_select"], group["max_select"], group_order,
                    ),
                )
                group_id = cur.fetchone()["id"]

                for option in group["options"]:
                    cur.execute(
                        """
                        INSERT INTO menu_customization_options (group_id, name, price_delta_cents, is_available)
                        VALUES (%s, %s, %s, true)
                        """,
                        (group_id, option["name"], option["price_delta_cents"]),
                    )

    return restaurant_id
