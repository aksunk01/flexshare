import pytest
from fastapi import HTTPException

from app.db import get_cursor
from app.services import listings as listings_svc
from app.services import transactions as txn_svc


def _flex_cents(user_id) -> int:
    with get_cursor() as cur:
        cur.execute("SELECT flex_points_cents FROM dining_balances WHERE user_id = %s", (user_id,))
        return cur.fetchone()["flex_points_cents"]


def test_reservation_cannot_exceed_sellers_available_balance(make_user):
    seller = make_user("seller1@test.local", flex_cents=500)
    buyer = make_user("buyer1@test.local")
    listing = listings_svc.create_listing(seller, "Too expensive", "", price_cents=1000)

    with pytest.raises(HTTPException) as exc_info:
        txn_svc.accept_from_listing(buyer, listing["id"])
    assert exc_info.value.status_code == 422
    assert _flex_cents(seller) == 500  # untouched


def test_mark_placed_deducts_sellers_balance_exactly_once(make_user):
    seller = make_user("seller2@test.local", flex_cents=1000)
    buyer = make_user("buyer2@test.local")
    listing = listings_svc.create_listing(seller, "A meal", "", price_cents=500)

    txn = txn_svc.accept_from_listing(buyer, listing["id"])
    assert _flex_cents(seller) == 1000  # reserved, not yet deducted

    first = txn_svc.mark_placed(txn["id"], seller)
    assert first["status"] == "placed"
    assert _flex_cents(seller) == 500

    # Duplicate/retried call must be a no-op, not a second deduction.
    second = txn_svc.mark_placed(txn["id"], seller)
    assert second["status"] == "placed"
    assert _flex_cents(seller) == 500


def test_cancel_releases_reservation_without_balance_change(make_user):
    seller = make_user("seller3@test.local", flex_cents=1000)
    buyer = make_user("buyer3@test.local")
    listing = listings_svc.create_listing(seller, "A meal", "", price_cents=500)

    txn = txn_svc.accept_from_listing(buyer, listing["id"])
    cancelled = txn_svc.cancel_transaction(txn["id"], buyer)

    assert cancelled["status"] == "cancelled"
    assert _flex_cents(seller) == 1000

    with get_cursor() as cur:
        cur.execute("SELECT status FROM balance_reservations WHERE transaction_id = %s", (txn["id"],))
        assert cur.fetchone()["status"] == "released"
        cur.execute("SELECT status FROM listings WHERE id = %s", (listing["id"],))
        assert cur.fetchone()["status"] == "active"  # reverted so it can be re-bought


def test_cannot_double_claim_a_listing(make_user):
    seller = make_user("seller4@test.local", flex_cents=1000)
    buyer_a = make_user("buyera4@test.local")
    buyer_b = make_user("buyerb4@test.local")
    listing = listings_svc.create_listing(seller, "A meal", "", price_cents=500)

    txn_svc.accept_from_listing(buyer_a, listing["id"])
    with pytest.raises(HTTPException) as exc_info:
        txn_svc.accept_from_listing(buyer_b, listing["id"])
    assert exc_info.value.status_code == 409
