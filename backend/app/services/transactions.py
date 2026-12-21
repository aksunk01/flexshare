"""Transaction lifecycle: accept -> placed -> completed, or cancelled/expired.

All balance mutation happens here, under row locks, so the reservation and
deduction invariants hold regardless of concurrent requests.

Whose balance moves: the SELLER's. A seller is the party with dining balance
to spare; they spend their own Flex Points to cover a buyer's meal (via a
listing they posted, or by fulfilling a buyer's request), and are repaid by
the buyer outside the platform (cash/Venmo/etc, not tracked here). The buyer
in a FlexShare transaction is requesting/accepting a meal, not spending Flex
Points through the app. This matches the spec's own framing ("meal
requests, seller listings") and "deduct ... when the seller marks an order
as placed" literally: it's the seller's balance that gets reserved at
accept time and deducted at placement.
"""

from uuid import UUID

from fastapi import HTTPException
from psycopg import Cursor

from ..db import get_cursor
from . import balances as bal
from . import listings as listings_svc
from . import ordering as ordering_svc
from . import requests as requests_svc
from .notifications import notify


def _balance_snapshot(cur: Cursor, user_id: UUID) -> dict:
    cur.execute(
        "SELECT flex_points_cents, meal_swipes, cardinal_cash_cents FROM dining_balances WHERE user_id = %s",
        (user_id,),
    )
    return cur.fetchone()


def get_transaction(transaction_id: UUID, acting_user_id: UUID) -> dict:
    with get_cursor() as cur:
        cur.execute("SELECT * FROM transactions WHERE id = %s", (transaction_id,))
        txn = cur.fetchone()
    if txn is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if acting_user_id not in (txn["buyer_id"], txn["seller_id"]):
        raise HTTPException(status_code=403, detail="Not a party to this transaction")
    if txn["request_id"] is not None:
        txn["request_items"] = ordering_svc.get_request_items(txn["request_id"])
    return txn


def list_for_user(user_id: UUID) -> list[dict]:
    with get_cursor() as cur:
        cur.execute(
            "SELECT * FROM transactions WHERE buyer_id = %s OR seller_id = %s ORDER BY accepted_at DESC",
            (user_id, user_id),
        )
        return cur.fetchall()


def _create_accepted_transaction(
    cur: Cursor, buyer_id: UUID, seller_id: UUID, amount_cents: int,
    listing_id: UUID | None, request_id: UUID | None,
) -> dict:
    """Shared by both accept paths, after the listing/request has already
    been atomically claimed by the caller. Reserves the seller's Flex Points
    (see module docstring) and records the transaction.
    """
    balance_row = bal.lock_balance_row(cur, seller_id)
    available = bal.available_flex_points_cents(cur, seller_id, balance_row)
    if amount_cents > available:
        raise HTTPException(
            status_code=422,
            detail=f"Insufficient Flex Points: {amount_cents} requested, {available} available",
        )

    cur.execute(
        """
        INSERT INTO transactions (buyer_id, seller_id, listing_id, request_id, amount_cents, status)
        VALUES (%s, %s, %s, %s, %s, 'accepted')
        RETURNING *
        """,
        (buyer_id, seller_id, listing_id, request_id, amount_cents),
    )
    txn = cur.fetchone()

    cur.execute(
        "INSERT INTO balance_reservations (user_id, transaction_id, flex_points_cents, status) "
        "VALUES (%s, %s, %s, 'active') RETURNING id",
        (seller_id, txn["id"], amount_cents),
    )
    reservation_id = cur.fetchone()["id"]
    cur.execute(
        "UPDATE transactions SET reservation_id = %s WHERE id = %s RETURNING *",
        (reservation_id, txn["id"]),
    )
    txn = cur.fetchone()

    bal.record_history(
        cur, seller_id, "reservation_hold", 0, _balance_snapshot(cur, seller_id),
        related_transaction_id=txn["id"], note=f"Held {amount_cents} cents for transaction",
    )
    notify(cur, buyer_id, "transaction_accepted", {"transaction_id": str(txn["id"])})
    return txn


def accept_from_listing(buyer_id: UUID, listing_id: UUID) -> dict:
    """Buyer accepts a seller's listing at its listed price. Claiming the
    listing (active -> fulfilled) and reserving the seller's balance happen
    in one DB transaction, so a concurrent second buyer can't double-book it.
    """
    with get_cursor() as cur:
        listing = listings_svc.claim_for_transaction(cur, listing_id)
        if listing is None:
            raise HTTPException(status_code=409, detail="Listing no longer available")
        if listing["seller_id"] == buyer_id:
            raise HTTPException(status_code=422, detail="Cannot transact with yourself")
        return _create_accepted_transaction(
            cur, buyer_id, listing["seller_id"], listing["price_cents"], listing_id, None
        )


def accept_from_request(seller_id: UUID, request_id: UUID, amount_cents: int | None = None) -> dict:
    """Seller fulfils a buyer's request, at up to the request's max price."""
    with get_cursor() as cur:
        request = requests_svc.claim_for_transaction(cur, request_id)
        if request is None:
            raise HTTPException(status_code=409, detail="Request no longer available")
        if request["requester_id"] == seller_id:
            raise HTTPException(status_code=422, detail="Cannot transact with yourself")
        agreed_amount = amount_cents if amount_cents is not None else request["max_price_cents"]
        if agreed_amount <= 0 or agreed_amount > request["max_price_cents"]:
            raise HTTPException(
                status_code=422,
                detail=f"amount_cents must be between 1 and the request's max of {request['max_price_cents']}",
            )
        return _create_accepted_transaction(
            cur, request["requester_id"], seller_id, agreed_amount, None, request_id
        )


def mark_placed(transaction_id: UUID, acting_user_id: UUID) -> dict:
    """Seller marks the order placed. Deducts the seller's own reserved Flex
    Points exactly once: the WHERE status = 'accepted' guard means a retried
    or duplicate call affects zero rows and is a no-op, not a double deduction.
    """
    with get_cursor() as cur:
        cur.execute("SELECT * FROM transactions WHERE id = %s FOR UPDATE", (transaction_id,))
        existing = cur.fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Transaction not found")
        if existing["seller_id"] != acting_user_id:
            raise HTTPException(status_code=403, detail="Only the seller can mark an order placed")

        cur.execute(
            """
            UPDATE transactions SET status = 'placed', placed_at = now()
            WHERE id = %s AND status = 'accepted'
            RETURNING *
            """,
            (transaction_id,),
        )
        txn = cur.fetchone()
        if txn is None:
            if existing["status"] == "placed":
                return existing
            raise HTTPException(
                status_code=409, detail=f"Cannot mark placed from status '{existing['status']}'"
            )

        seller_id = txn["seller_id"]
        bal.lock_balance_row(cur, seller_id)
        cur.execute(
            "UPDATE dining_balances SET flex_points_cents = flex_points_cents - %s, updated_at = now() WHERE user_id = %s",
            (txn["amount_cents"], seller_id),
        )
        cur.execute(
            "UPDATE balance_reservations SET status = 'captured', captured_at = now() WHERE id = %s",
            (txn["reservation_id"],),
        )
        bal.record_history(
            cur, seller_id, "deduction", -txn["amount_cents"], _balance_snapshot(cur, seller_id),
            related_transaction_id=txn["id"], note="Order marked placed by seller",
        )
        notify(cur, txn["buyer_id"], "transaction_placed", {"transaction_id": str(txn["id"])})
    return txn


def complete_transaction(transaction_id: UUID, acting_user_id: UUID) -> dict:
    with get_cursor() as cur:
        cur.execute("SELECT * FROM transactions WHERE id = %s FOR UPDATE", (transaction_id,))
        existing = cur.fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Transaction not found")
        if existing["buyer_id"] != acting_user_id:
            raise HTTPException(status_code=403, detail="Only the buyer can confirm completion")

        cur.execute(
            "UPDATE transactions SET status = 'completed', completed_at = now() WHERE id = %s AND status = 'placed' RETURNING *",
            (transaction_id,),
        )
        txn = cur.fetchone()
        if txn is None:
            if existing["status"] == "completed":
                return existing
            raise HTTPException(
                status_code=409, detail=f"Cannot complete from status '{existing['status']}'"
            )
        if txn["request_id"] is not None:
            requests_svc.mark_fulfilled(cur, txn["request_id"])
        notify(cur, txn["seller_id"], "transaction_completed", {"transaction_id": str(txn["id"])})
    return txn


def cancel_transaction(transaction_id: UUID, acting_user_id: UUID) -> dict:
    """Cancellable only from 'accepted' (before the deduction happens) by
    either party. Releases the hold without changing the seller's balance.
    """
    with get_cursor() as cur:
        cur.execute("SELECT * FROM transactions WHERE id = %s FOR UPDATE", (transaction_id,))
        existing = cur.fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Transaction not found")
        if acting_user_id not in (existing["buyer_id"], existing["seller_id"]):
            raise HTTPException(status_code=403, detail="Not a party to this transaction")

        cur.execute(
            "UPDATE transactions SET status = 'cancelled', cancelled_at = now() WHERE id = %s AND status = 'accepted' RETURNING *",
            (transaction_id,),
        )
        txn = cur.fetchone()
        if txn is None:
            if existing["status"] == "cancelled":
                return existing
            raise HTTPException(
                status_code=409, detail=f"Cannot cancel from status '{existing['status']}'"
            )

        cur.execute(
            "UPDATE balance_reservations SET status = 'released', released_at = now() WHERE id = %s AND status = 'active'",
            (txn["reservation_id"],),
        )
        if txn["listing_id"] is not None:
            listings_svc.mark_active(cur, txn["listing_id"])
        if txn["request_id"] is not None:
            requests_svc.mark_open(cur, txn["request_id"])
        bal.record_history(
            cur, txn["seller_id"], "reservation_release", 0, _balance_snapshot(cur, txn["seller_id"]),
            related_transaction_id=txn["id"], note="Transaction cancelled",
        )
        other_party = txn["seller_id"] if acting_user_id == txn["buyer_id"] else txn["buyer_id"]
        notify(cur, other_party, "transaction_cancelled", {"transaction_id": str(txn["id"])})
    return txn
