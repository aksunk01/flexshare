import pytest

from app.db import get_cursor
from app.dining.mock_provider import MockDiningProvider
from app.dining.provider import DiningProviderUnavailable


async def _balances(user_id):
    return await MockDiningProvider().get_balances(user_id)


@pytest.mark.asyncio
async def test_unlimited_meal_swipes_reported_as_none(make_user):
    user = make_user("unlimited@test.local", flex_cents=100, meal_swipes=None, cash_cents=0)
    balances = await _balances(user)
    assert balances.meal_swipes is None


@pytest.mark.asyncio
async def test_simulate_unavailable_raises(make_user):
    user = make_user("unavailable@test.local", flex_cents=100)
    with get_cursor() as cur:
        cur.execute("UPDATE dining_balances SET simulate_unavailable = true WHERE user_id = %s", (user,))
    with pytest.raises(DiningProviderUnavailable):
        await _balances(user)


@pytest.mark.asyncio
async def test_simulate_insufficient_funds_reports_zero_flex_points(make_user):
    user = make_user("insufficient@test.local", flex_cents=5000)
    with get_cursor() as cur:
        cur.execute(
            "UPDATE dining_balances SET simulate_insufficient_funds = true WHERE user_id = %s", (user,)
        )
    balances = await _balances(user)
    assert balances.flex_points_cents == 0
