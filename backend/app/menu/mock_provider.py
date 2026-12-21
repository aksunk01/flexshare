from datetime import datetime, timedelta, timezone
from uuid import UUID

from ..db import get_cursor
from . import catalog_data
from .provider import (
    CustomizationGroup,
    CustomizationOption,
    Menu,
    MenuCategory,
    MenuItem,
    MenuProvider,
    MenuProviderUnavailable,
    Restaurant,
    RestaurantNotFound,
)

RESTAURANT_TTL = timedelta(minutes=30)
MENU_TTL = timedelta(minutes=15)


def _get_state(cur) -> dict:
    cur.execute("SELECT simulate_unavailable FROM menu_provider_state LIMIT 1")
    return cur.fetchone()


def _catalog_by_external_id() -> dict[str, dict]:
    return {r["external_id"]: r for r in catalog_data.CATALOG}


class MockMenuProvider(MenuProvider):
    """Reads/writes the Postgres menu-catalog cache tables.

    The mock "source" is the catalog in catalog_data.py; "resyncing" just
    means re-upserting that same fixed catalog and bumping last_synced_at, so
    the TTL/staleness/simulate_unavailable machinery is real and testable even
    though nothing actually changes. A real GrubhubMenuProvider would plug
    into the same resync hook.
    """

    def _resync_restaurants_if_stale(self, cur, now: datetime) -> None:
        for entry in catalog_data.CATALOG:
            cur.execute(
                "SELECT last_synced_at FROM restaurants WHERE external_id = %s", (entry["external_id"],)
            )
            row = cur.fetchone()
            if row is None or now - row["last_synced_at"] > RESTAURANT_TTL:
                catalog_data.upsert_restaurant(cur, entry)

    def _resync_menu_if_stale(self, cur, restaurant_row: dict, now: datetime) -> None:
        entry = _catalog_by_external_id().get(restaurant_row["external_id"])
        if entry is None:
            return
        if now - restaurant_row["last_synced_at"] > MENU_TTL:
            catalog_data.upsert_restaurant(cur, entry)

    def _to_restaurant(self, row: dict, forced_stale: bool, now: datetime) -> Restaurant:
        is_stale = forced_stale or (now - row["last_synced_at"] > RESTAURANT_TTL)
        return Restaurant(
            id=row["id"],
            name=row["name"],
            image_url=row["image_url"],
            location=row["location"],
            hours_text=row["hours_text"],
            is_open=row["is_open"],
            payment_methods=row["payment_methods"],
            source=row["source"],
            is_stale=is_stale,
            last_synced_at=row["last_synced_at"],
        )

    def _load_categories(self, cur, restaurant_id: UUID) -> list[MenuCategory]:
        cur.execute(
            "SELECT * FROM menu_categories WHERE restaurant_id = %s ORDER BY sort_order", (restaurant_id,)
        )
        categories = []
        for cat in cur.fetchall():
            cur.execute("SELECT * FROM menu_items WHERE category_id = %s ORDER BY name", (cat["id"],))
            items = []
            for item in cur.fetchall():
                cur.execute(
                    "SELECT * FROM menu_customization_groups WHERE menu_item_id = %s ORDER BY sort_order",
                    (item["id"],),
                )
                groups = []
                for group in cur.fetchall():
                    cur.execute(
                        "SELECT * FROM menu_customization_options WHERE group_id = %s ORDER BY name",
                        (group["id"],),
                    )
                    options = [
                        CustomizationOption(
                            id=o["id"], name=o["name"],
                            price_delta_cents=o["price_delta_cents"], is_available=o["is_available"],
                        )
                        for o in cur.fetchall()
                    ]
                    groups.append(CustomizationGroup(
                        id=group["id"], name=group["name"], is_required=group["is_required"],
                        min_select=group["min_select"], max_select=group["max_select"], options=options,
                    ))
                items.append(MenuItem(
                    id=item["id"], category_id=item["category_id"], name=item["name"],
                    description=item["description"], price_cents=item["price_cents"],
                    image_url=item["image_url"], is_available=item["is_available"],
                    customization_groups=groups,
                ))
            categories.append(MenuCategory(id=cat["id"], name=cat["name"], sort_order=cat["sort_order"], items=items))
        return categories

    async def list_restaurants(self) -> list[Restaurant]:
        now = datetime.now(timezone.utc)
        with get_cursor() as cur:
            state = _get_state(cur)
            if not state["simulate_unavailable"]:
                self._resync_restaurants_if_stale(cur, now)
            cur.execute("SELECT * FROM restaurants ORDER BY name")
            rows = cur.fetchall()
        if not rows:
            raise MenuProviderUnavailable("menu catalog is empty and the provider is unavailable")
        return [self._to_restaurant(row, state["simulate_unavailable"], now) for row in rows]

    async def get_restaurant(self, restaurant_id: UUID) -> Restaurant:
        now = datetime.now(timezone.utc)
        with get_cursor() as cur:
            state = _get_state(cur)
            cur.execute("SELECT * FROM restaurants WHERE id = %s", (restaurant_id,))
            row = cur.fetchone()
        if row is None:
            raise RestaurantNotFound(str(restaurant_id))
        return self._to_restaurant(row, state["simulate_unavailable"], now)

    async def get_menu(self, restaurant_id: UUID) -> Menu:
        now = datetime.now(timezone.utc)
        with get_cursor() as cur:
            state = _get_state(cur)
            cur.execute("SELECT * FROM restaurants WHERE id = %s", (restaurant_id,))
            row = cur.fetchone()
            if row is None:
                raise RestaurantNotFound(str(restaurant_id))
            if not state["simulate_unavailable"]:
                self._resync_menu_if_stale(cur, row, now)
                cur.execute("SELECT * FROM restaurants WHERE id = %s", (restaurant_id,))
                row = cur.fetchone()
            categories = self._load_categories(cur, restaurant_id)
        restaurant = self._to_restaurant(row, state["simulate_unavailable"], now)
        return Menu(restaurant=restaurant, categories=categories)


def get_menu_provider() -> MenuProvider:
    return MockMenuProvider()
