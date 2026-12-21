from abc import ABC, abstractmethod
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class CustomizationOption(BaseModel):
    id: UUID
    name: str
    price_delta_cents: int
    is_available: bool


class CustomizationGroup(BaseModel):
    id: UUID
    name: str
    is_required: bool
    min_select: int
    max_select: int
    options: list[CustomizationOption]


class MenuItem(BaseModel):
    id: UUID
    category_id: UUID
    name: str
    description: str
    price_cents: int
    image_url: str | None
    is_available: bool
    customization_groups: list[CustomizationGroup] = []


class MenuCategory(BaseModel):
    id: UUID
    name: str
    sort_order: int
    items: list[MenuItem] = []


class Restaurant(BaseModel):
    id: UUID
    name: str
    image_url: str | None
    location: str
    hours_text: str
    is_open: bool | None
    payment_methods: list[str]
    source: Literal["mock", "grubhub"]
    is_stale: bool
    last_synced_at: datetime


class Menu(BaseModel):
    restaurant: Restaurant
    categories: list[MenuCategory]


class MenuProviderUnavailable(Exception):
    """Raised when the menu catalog's upstream source cannot currently be reached
    and there is no cached data at all to fall back to."""


class RestaurantNotFound(Exception):
    """Raised when a restaurant id does not exist in the catalog."""


class MenuProvider(ABC):
    @abstractmethod
    async def list_restaurants(self) -> list[Restaurant]: ...

    @abstractmethod
    async def get_restaurant(self, restaurant_id: UUID) -> Restaurant: ...

    @abstractmethod
    async def get_menu(self, restaurant_id: UUID) -> Menu: ...
