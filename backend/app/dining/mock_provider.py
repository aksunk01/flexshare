from datetime import datetime, timedelta, timezone
from uuid import UUID

from ..db import get_cursor
from .provider import DiningBalanceProvider, DiningBalances, DiningProviderUnavailable


class MockDiningProvider(DiningBalanceProvider):
    """Reads simulated balances from the `dining_balances` table.

    Honors the three dev-only simulation flags on that row so the UI and
    tests can exercise error/edge states without a live provider.
    """

    async def get_balances(self, user_id: UUID) -> DiningBalances:
        with get_cursor() as cur:
            cur.execute(
                """
                SELECT flex_points_cents, meal_swipes, cardinal_cash_cents, source,
                       simulate_unavailable, simulate_stale, simulate_insufficient_funds,
                       updated_at
                FROM dining_balances WHERE user_id = %s
                """,
                (user_id,),
            )
            row = cur.fetchone()

        if row is None:
            raise DiningProviderUnavailable(f"no dining balance row for user {user_id}")

        if row["simulate_unavailable"]:
            raise DiningProviderUnavailable("dining balance service is simulated unavailable")

        is_stale = row["simulate_stale"]
        as_of = row["updated_at"] - timedelta(hours=6) if is_stale else datetime.now(timezone.utc)

        flex_points_cents = 0 if row["simulate_insufficient_funds"] else row["flex_points_cents"]

        return DiningBalances(
            flex_points_cents=flex_points_cents,
            meal_swipes=row["meal_swipes"],
            cardinal_cash_cents=row["cardinal_cash_cents"],
            source=row["source"],
            as_of=as_of,
            is_stale=is_stale,
        )


def get_dining_provider() -> DiningBalanceProvider:
    return MockDiningProvider()
