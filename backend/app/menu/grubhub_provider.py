"""Live Grubhub restaurant/menu retrieval -- NOT YET CONFIRMED.

grubhub_balance_poc.py confirmed the generic campus-card *balance* endpoint
works for a UofL account. Restaurant/menu browsing is a different, unrelated
part of Grubhub's API that has not been investigated or tested. Run
grubhub_menu_poc.py (read-only, interactive login with your own account) to
check whether a usable restaurant/menu endpoint exists, then update NOTES.md
with the findings before implementing this class for real. Until then, every
method here deliberately fails rather than guessing at endpoints.
"""

from uuid import UUID

from .provider import Menu, MenuProvider, MenuProviderUnavailable, Restaurant

_NOT_CONFIRMED = (
    "Live Grubhub restaurant/menu retrieval is not yet confirmed; "
    "run grubhub_menu_poc.py and see NOTES.md before enabling this provider."
)


class GrubhubMenuProvider(MenuProvider):
    async def list_restaurants(self) -> list[Restaurant]:
        raise MenuProviderUnavailable(_NOT_CONFIRMED)

    async def get_restaurant(self, restaurant_id: UUID) -> Restaurant:
        raise MenuProviderUnavailable(_NOT_CONFIRMED)

    async def get_menu(self, restaurant_id: UUID) -> Menu:
        raise MenuProviderUnavailable(_NOT_CONFIRMED)
