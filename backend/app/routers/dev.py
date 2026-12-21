"""Dev-only tooling: account switcher + balance admin controls. Every route
here is gated by require_dev_env, which 404s unless APP_ENV=development, so
none of this is reachable in production regardless of auth state.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from ..auth.deps import get_current_user, require_admin, require_dev_env, set_session_cookies
from ..auth.sessions import create_session
from ..db import get_cursor
from ..services import balances as bal
from .. import seed as seed_module

router = APIRouter(prefix="/dev", tags=["dev"], dependencies=[Depends(require_dev_env)])


@router.get("/accounts")
def list_accounts():
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT u.id, u.email, u.full_name, u.is_admin,
                   b.flex_points_cents, b.meal_swipes, b.cardinal_cash_cents,
                   b.simulate_unavailable, b.simulate_stale, b.simulate_insufficient_funds
            FROM users u JOIN dining_balances b ON b.user_id = u.id
            WHERE u.is_test_account = true
            ORDER BY u.full_name
            """
        )
        return cur.fetchall()


@router.post("/switch/{user_id}")
def switch_account(user_id: UUID, response: Response):
    with get_cursor() as cur:
        cur.execute("SELECT id FROM users WHERE id = %s AND is_test_account = true", (user_id,))
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Not a test account")
        session = create_session(cur, user_id)
    set_session_cookies(response, str(session["id"]), session["csrf_token"], session["expires_at"])
    return {"status": "switched"}


class BalanceAdminUpdate(BaseModel):
    flex_points_cents: int | None = None
    meal_swipes: int | None = None
    unlimited_meal_swipes: bool | None = None
    cardinal_cash_cents: int | None = None
    simulate_unavailable: bool | None = None
    simulate_stale: bool | None = None
    simulate_insufficient_funds: bool | None = None


@router.post("/balances/{user_id}")
def update_balance(user_id: UUID, body: BalanceAdminUpdate, admin: dict = Depends(require_admin)):
    fields: dict = {}
    if body.flex_points_cents is not None:
        if body.flex_points_cents < 0:
            raise HTTPException(status_code=422, detail="flex_points_cents cannot be negative")
        fields["flex_points_cents"] = body.flex_points_cents
    if body.unlimited_meal_swipes is True:
        fields["meal_swipes"] = None
    elif body.meal_swipes is not None:
        if body.meal_swipes < 0:
            raise HTTPException(status_code=422, detail="meal_swipes cannot be negative")
        fields["meal_swipes"] = body.meal_swipes
    if body.cardinal_cash_cents is not None:
        if body.cardinal_cash_cents < 0:
            raise HTTPException(status_code=422, detail="cardinal_cash_cents cannot be negative")
        fields["cardinal_cash_cents"] = body.cardinal_cash_cents
    for flag in ("simulate_unavailable", "simulate_stale", "simulate_insufficient_funds"):
        value = getattr(body, flag)
        if value is not None:
            fields[flag] = value

    if not fields:
        raise HTTPException(status_code=422, detail="No fields to update")

    set_clause = ", ".join(f"{name} = %s" for name in fields)
    with get_cursor() as cur:
        cur.execute(
            f"UPDATE dining_balances SET {set_clause}, updated_at = now() WHERE user_id = %s RETURNING *",
            (*fields.values(), user_id),
        )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="No balance row for that user")

        bal.record_history(
            cur, user_id, "manual_adjustment", 0,
            {
                "flex_points_cents": row["flex_points_cents"],
                "meal_swipes": row["meal_swipes"],
                "cardinal_cash_cents": row["cardinal_cash_cents"],
            },
            note=f"Dev admin update by {admin['email']}: {fields}",
        )
    return row


class MenuProviderStateUpdate(BaseModel):
    simulate_unavailable: bool


@router.post("/menu-provider")
def update_menu_provider_state(body: MenuProviderStateUpdate):
    with get_cursor() as cur:
        cur.execute(
            "UPDATE menu_provider_state SET simulate_unavailable = %s RETURNING *",
            (body.simulate_unavailable,),
        )
        return cur.fetchone()


class ResetRequest(BaseModel):
    confirm: str


@router.post("/reset")
def reset_database(body: ResetRequest):
    if body.confirm != "RESET":
        raise HTTPException(status_code=422, detail="Send {\"confirm\": \"RESET\"} to proceed")
    seed_module.reset_and_seed()
    return {"status": "reset"}
