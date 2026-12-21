from datetime import datetime
from uuid import UUID

from fastapi import HTTPException

from ..db import get_cursor
from ..menu.provider import Menu


def _index_menu(menu: Menu) -> dict:
    """menu_item_id -> {"item": MenuItem, "options": {option_id: (group, option)}}"""
    index = {}
    for category in menu.categories:
        for item in category.items:
            options = {}
            for group in item.customization_groups:
                for option in group.options:
                    options[option.id] = (group, option)
            index[item.id] = {"item": item, "options": options}
    return index


def _validate_and_price_line(item_index: dict, cart_item) -> dict:
    entry = item_index.get(cart_item.menu_item_id)
    if entry is None:
        raise HTTPException(status_code=422, detail="Item is not on this restaurant's menu")
    item = entry["item"]
    if not item.is_available:
        raise HTTPException(status_code=422, detail=f"'{item.name}' is not currently available")

    selected_counts: dict[UUID, int] = {}
    customizations = []
    delta_total = 0
    for option_id in cart_item.selected_option_ids:
        found = entry["options"].get(option_id)
        if found is None:
            raise HTTPException(status_code=422, detail=f"Invalid customization option for '{item.name}'")
        group, option = found
        if not option.is_available:
            raise HTTPException(status_code=422, detail=f"'{option.name}' is no longer available")
        selected_counts[group.id] = selected_counts.get(group.id, 0) + 1
        delta_total += option.price_delta_cents
        customizations.append(
            {"group_name": group.name, "option_name": option.name, "price_delta_cents": option.price_delta_cents}
        )

    for group in item.customization_groups:
        chosen = selected_counts.get(group.id, 0)
        if chosen < group.min_select or chosen > group.max_select:
            raise HTTPException(
                status_code=422,
                detail=f"'{group.name}' requires between {group.min_select} and {group.max_select} selection(s) for '{item.name}'",
            )

    line_total_cents = (item.price_cents + delta_total) * cart_item.quantity
    return {
        "menu_item_id": item.id,
        "item_name": item.name,
        "quantity": cart_item.quantity,
        "base_price_cents": item.price_cents,
        "special_instructions": cart_item.special_instructions,
        "line_total_cents": line_total_cents,
        "customizations": customizations,
    }


def create_request_from_cart(
    requester_id: UUID,
    restaurant_id: UUID,
    restaurant_name: str,
    menu: Menu,
    cart_items: list,
    buyer_offer_cents: int,
    client_total_cents: int,
    pickup_time: datetime | None,
    instructions: str,
    expires_at: datetime | None,
) -> dict:
    item_index = _index_menu(menu)
    lines = [_validate_and_price_line(item_index, cart_item) for cart_item in cart_items]
    estimated_total_cents = sum(line["line_total_cents"] for line in lines)

    if client_total_cents != estimated_total_cents:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "The menu price changed since you built this cart. Review and resubmit.",
                "new_total_cents": estimated_total_cents,
            },
        )

    first_name = lines[0]["item_name"]
    title = (
        f"{first_name} from {restaurant_name}"
        if len(lines) == 1
        else f"{first_name} +{len(lines) - 1} more from {restaurant_name}"
    )

    with get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO requests (requester_id, title, description, max_price_cents,
                                   restaurant_id, restaurant_name, estimated_total_cents, pickup_time, expires_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING *
            """,
            (
                requester_id, title, instructions, buyer_offer_cents,
                restaurant_id, restaurant_name, estimated_total_cents, pickup_time, expires_at,
            ),
        )
        request_row = cur.fetchone()

        for line in lines:
            cur.execute(
                """
                INSERT INTO request_items (request_id, menu_item_id, item_name, quantity,
                                            base_price_cents, special_instructions, line_total_cents)
                VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id
                """,
                (
                    request_row["id"], line["menu_item_id"], line["item_name"], line["quantity"],
                    line["base_price_cents"], line["special_instructions"], line["line_total_cents"],
                ),
            )
            request_item_id = cur.fetchone()["id"]
            for c in line["customizations"]:
                cur.execute(
                    """
                    INSERT INTO request_item_customizations (request_item_id, group_name, option_name, price_delta_cents)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (request_item_id, c["group_name"], c["option_name"], c["price_delta_cents"]),
                )

    return request_row


def get_request_items(request_id: UUID) -> list[dict]:
    """Itemized snapshot for a cart-built request, or [] for a free-text one."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT * FROM request_items WHERE request_id = %s ORDER BY item_name", (request_id,)
        )
        items = cur.fetchall()
        for item in items:
            cur.execute(
                "SELECT group_name, option_name, price_delta_cents FROM request_item_customizations "
                "WHERE request_item_id = %s ORDER BY group_name",
                (item["id"],),
            )
            item["customizations"] = cur.fetchall()
    return items
