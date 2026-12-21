import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.menu.mock_provider import MockMenuProvider
from app.services import ordering as ordering_svc
from app.services import transactions as txn_svc


def _cart_item(menu_item_id, quantity=1, selected_option_ids=None, special_instructions=""):
    return SimpleNamespace(
        menu_item_id=menu_item_id,
        quantity=quantity,
        selected_option_ids=selected_option_ids or [],
        special_instructions=special_instructions,
    )


async def _menu_for(name: str):
    restaurants = await MockMenuProvider().list_restaurants()
    restaurant = next(r for r in restaurants if r.name == name)
    return await MockMenuProvider().get_menu(restaurant.id)


def _find_item(menu, name):
    return next(item for cat in menu.categories for item in cat.items if item.name == name)


@pytest.mark.asyncio
async def test_happy_path_creates_request_with_snapshot(make_user):
    buyer = make_user("buyer1@test.local")
    menu = await _menu_for("Zen Sushi")
    item = _find_item(menu, "California Maki")  # no customizations, 699 cents

    request_row = ordering_svc.create_request_from_cart(
        requester_id=buyer,
        restaurant_id=menu.restaurant.id,
        restaurant_name=menu.restaurant.name,
        menu=menu,
        cart_items=[_cart_item(item.id, quantity=2, special_instructions="extra spicy")],
        buyer_offer_cents=2000,
        client_total_cents=1398,
        pickup_time=None,
        instructions="meet at the union",
        expires_at=None,
    )

    assert request_row["restaurant_id"] == menu.restaurant.id
    assert request_row["estimated_total_cents"] == 1398
    assert request_row["max_price_cents"] == 2000

    items = ordering_svc.get_request_items(request_row["id"])
    assert len(items) == 1
    assert items[0]["item_name"] == "California Maki"
    assert items[0]["quantity"] == 2
    assert items[0]["line_total_cents"] == 1398
    assert items[0]["special_instructions"] == "extra spicy"


@pytest.mark.asyncio
async def test_customization_price_deltas_included_in_total(make_user):
    buyer = make_user("buyer2@test.local")
    menu = await _menu_for("Global Eats")
    item = _find_item(menu, "BYO Burrito Bowl")  # base 929
    proteins_group = next(g for g in item.customization_groups if g.name == "Proteins")
    barbacoa = next(o for o in proteins_group.options if o.name == "Barbacoa")  # +569
    addons_group = next(g for g in item.customization_groups if g.name == "Add-ons")
    extra_protein = next(o for o in addons_group.options if o.name == "Extra Protein")  # +199

    request_row = ordering_svc.create_request_from_cart(
        requester_id=buyer,
        restaurant_id=menu.restaurant.id,
        restaurant_name=menu.restaurant.name,
        menu=menu,
        cart_items=[_cart_item(item.id, quantity=1, selected_option_ids=[barbacoa.id, extra_protein.id])],
        buyer_offer_cents=2000,
        client_total_cents=1697,  # 929 + 569 + 199
        pickup_time=None,
        instructions="",
        expires_at=None,
    )

    assert request_row["estimated_total_cents"] == 1697


@pytest.mark.asyncio
async def test_missing_required_customization_rejected(make_user):
    buyer = make_user("buyer3@test.local")
    menu = await _menu_for("Global Eats")
    item = _find_item(menu, "BYO Burrito Bowl")  # Proteins is required

    with pytest.raises(HTTPException) as exc_info:
        ordering_svc.create_request_from_cart(
            requester_id=buyer, restaurant_id=menu.restaurant.id, restaurant_name=menu.restaurant.name,
            menu=menu, cart_items=[_cart_item(item.id)], buyer_offer_cents=1500,
            client_total_cents=929, pickup_time=None, instructions="", expires_at=None,
        )
    assert exc_info.value.status_code == 422


@pytest.mark.asyncio
async def test_invalid_option_id_rejected(make_user):
    buyer = make_user("buyer4@test.local")
    menu = await _menu_for("Zen Sushi")
    item = _find_item(menu, "California Maki")

    with pytest.raises(HTTPException) as exc_info:
        ordering_svc.create_request_from_cart(
            requester_id=buyer, restaurant_id=menu.restaurant.id, restaurant_name=menu.restaurant.name,
            menu=menu, cart_items=[_cart_item(item.id, selected_option_ids=[uuid.uuid4()])],
            buyer_offer_cents=1500, client_total_cents=699, pickup_time=None, instructions="", expires_at=None,
        )
    assert exc_info.value.status_code == 422


@pytest.mark.asyncio
async def test_unavailable_item_rejected(make_user):
    buyer = make_user("buyer5@test.local")
    menu = await _menu_for("Zen Sushi")
    item = _find_item(menu, "Seaweed Salad")  # is_available=False

    with pytest.raises(HTTPException) as exc_info:
        ordering_svc.create_request_from_cart(
            requester_id=buyer, restaurant_id=menu.restaurant.id, restaurant_name=menu.restaurant.name,
            menu=menu, cart_items=[_cart_item(item.id)], buyer_offer_cents=1000,
            client_total_cents=599, pickup_time=None, instructions="", expires_at=None,
        )
    assert exc_info.value.status_code == 422


@pytest.mark.asyncio
async def test_item_from_another_restaurant_rejected(make_user):
    buyer = make_user("buyer6@test.local")
    restaurants = await MockMenuProvider().list_restaurants()
    zen_sushi = next(r for r in restaurants if r.name == "Zen Sushi")
    global_eats = next(r for r in restaurants if r.name == "Global Eats")
    zen_sushi_menu = await MockMenuProvider().get_menu(zen_sushi.id)
    global_eats_menu = await MockMenuProvider().get_menu(global_eats.id)
    global_eats_item = _find_item(global_eats_menu, "BYO Burrito Bowl")

    with pytest.raises(HTTPException) as exc_info:
        ordering_svc.create_request_from_cart(
            requester_id=buyer, restaurant_id=zen_sushi.id, restaurant_name=zen_sushi.name,
            menu=zen_sushi_menu, cart_items=[_cart_item(global_eats_item.id)], buyer_offer_cents=1000,
            client_total_cents=929, pickup_time=None, instructions="", expires_at=None,
        )
    assert exc_info.value.status_code == 422


@pytest.mark.asyncio
async def test_stale_client_total_returns_409_with_fresh_total(make_user):
    buyer = make_user("buyer7@test.local")
    menu = await _menu_for("Zen Sushi")
    item = _find_item(menu, "California Maki")  # 699

    with pytest.raises(HTTPException) as exc_info:
        ordering_svc.create_request_from_cart(
            requester_id=buyer, restaurant_id=menu.restaurant.id, restaurant_name=menu.restaurant.name,
            menu=menu, cart_items=[_cart_item(item.id)], buyer_offer_cents=1500,
            client_total_cents=999, pickup_time=None, instructions="", expires_at=None,
        )
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["new_total_cents"] == 699


@pytest.mark.asyncio
async def test_accept_from_request_works_on_cart_built_request(make_user):
    buyer = make_user("buyer8@test.local")
    seller = make_user("seller8@test.local", flex_cents=5000)
    menu = await _menu_for("Zen Sushi")
    item = _find_item(menu, "California Maki")

    request_row = ordering_svc.create_request_from_cart(
        requester_id=buyer, restaurant_id=menu.restaurant.id, restaurant_name=menu.restaurant.name,
        menu=menu, cart_items=[_cart_item(item.id)], buyer_offer_cents=1200,
        client_total_cents=699, pickup_time=None, instructions="", expires_at=None,
    )

    txn = txn_svc.accept_from_request(seller, request_row["id"])
    assert txn["amount_cents"] == 1200

    full_txn = txn_svc.get_transaction(txn["id"], seller)
    assert full_txn["request_items"][0]["item_name"] == "California Maki"
