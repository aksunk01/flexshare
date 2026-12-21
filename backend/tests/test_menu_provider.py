import pytest

from app.db import get_cursor
from app.menu import catalog_data
from app.menu.mock_provider import MockMenuProvider
from app.menu.provider import MenuProviderUnavailable, RestaurantNotFound


@pytest.mark.asyncio
async def test_list_restaurants_returns_seeded_catalog():
    restaurants = await MockMenuProvider().list_restaurants()
    assert len(restaurants) == len(catalog_data.CATALOG)
    assert {r.name for r in restaurants} == {entry["name"] for entry in catalog_data.CATALOG}
    assert all(r.source == "mock" for r in restaurants)
    assert all(r.is_stale is False for r in restaurants)


@pytest.mark.asyncio
async def test_get_menu_includes_categories_items_and_customizations():
    restaurants = await MockMenuProvider().list_restaurants()
    zen_sushi = next(r for r in restaurants if r.name == "Zen Sushi")

    menu = await MockMenuProvider().get_menu(zen_sushi.id)

    assert menu.restaurant.id == zen_sushi.id
    assert any(cat.name == "Poke Bowls" for cat in menu.categories)
    poke_bowl = next(item for cat in menu.categories for item in cat.items if item.name == "CYO Poke Bowl - 1 Protein")
    assert poke_bowl.price_cents == 1199
    base_group = next(g for g in poke_bowl.customization_groups if g.name == "Base")
    assert base_group.is_required is True
    assert {o.name for o in base_group.options} == {"Sushi Rice", "Lettuce"}

    unavailable_item = next(
        item for cat in menu.categories for item in cat.items if item.name == "Seaweed Salad"
    )
    assert unavailable_item.is_available is False


@pytest.mark.asyncio
async def test_get_menu_unknown_restaurant_raises_not_found():
    import uuid

    with pytest.raises(RestaurantNotFound):
        await MockMenuProvider().get_menu(uuid.uuid4())


@pytest.mark.asyncio
async def test_simulate_unavailable_serves_stale_cached_restaurants():
    restaurants = await MockMenuProvider().list_restaurants()
    assert restaurants

    with get_cursor() as cur:
        cur.execute("UPDATE menu_provider_state SET simulate_unavailable = true")

    stale_restaurants = await MockMenuProvider().list_restaurants()
    assert len(stale_restaurants) == len(restaurants)
    assert all(r.is_stale is True for r in stale_restaurants)


@pytest.mark.asyncio
async def test_simulate_unavailable_with_empty_cache_raises():
    with get_cursor() as cur:
        cur.execute("UPDATE menu_provider_state SET simulate_unavailable = true")

    with pytest.raises(MenuProviderUnavailable):
        await MockMenuProvider().list_restaurants()
