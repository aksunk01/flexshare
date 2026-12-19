from abc import ABC, abstractmethod
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class DiningBalances(BaseModel):
    flex_points_cents: int
    meal_swipes: int | None  # None = unlimited plan
    cardinal_cash_cents: int
    source: Literal["mock", "grubhub"]
    as_of: datetime
    is_stale: bool


class DiningProviderUnavailable(Exception):
    """Raised when the dining balance service cannot currently be reached."""


class DiningBalanceProvider(ABC):
    @abstractmethod
    async def get_balances(self, user_id: UUID) -> DiningBalances: ...
