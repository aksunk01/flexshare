from uuid import UUID

from fastapi import HTTPException

from ..db import get_cursor


def create_listing(seller_id: UUID, title: str, description: str, price_cents: int) -> dict:
    with get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO listings (seller_id, title, description, price_cents)
            VALUES (%s, %s, %s, %s) RETURNING *
            """,
            (seller_id, title, description, price_cents),
        )
        return cur.fetchone()


def browse_listings(status: str = "active") -> list[dict]:
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT l.*, u.full_name AS seller_name
            FROM listings l JOIN users u ON u.id = l.seller_id
            WHERE l.status = %s ORDER BY l.created_at DESC
            """,
            (status,),
        )
        return cur.fetchall()


def get_listing(listing_id: UUID) -> dict:
    with get_cursor() as cur:
        cur.execute("SELECT * FROM listings WHERE id = %s", (listing_id,))
        row = cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Listing not found")
    return row


def cancel_listing(listing_id: UUID, acting_user_id: UUID) -> dict:
    with get_cursor() as cur:
        cur.execute(
            "UPDATE listings SET status = 'cancelled' WHERE id = %s AND seller_id = %s AND status = 'active' RETURNING *",
            (listing_id, acting_user_id),
        )
        row = cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Listing not found, not yours, or not active")
    return row


def claim_for_transaction(cur, listing_id: UUID) -> dict | None:
    """Atomically claims an active listing (active -> fulfilled). Returns the
    listing row if this call won the race, None if it was already taken.
    Called from within the transaction service's own DB transaction/cursor.
    """
    cur.execute(
        "UPDATE listings SET status = 'fulfilled' WHERE id = %s AND status = 'active' RETURNING *",
        (listing_id,),
    )
    return cur.fetchone()


def mark_active(cur, listing_id: UUID) -> None:
    """Reverts a listing to active, e.g. when its transaction is cancelled."""
    cur.execute(
        "UPDATE listings SET status = 'active' WHERE id = %s AND status = 'fulfilled'", (listing_id,)
    )
