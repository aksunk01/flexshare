from uuid import UUID

from fastapi import HTTPException

from ..db import get_cursor
from . import ordering as ordering_svc


def create_request(requester_id: UUID, title: str, description: str, max_price_cents: int) -> dict:
    with get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO requests (requester_id, title, description, max_price_cents)
            VALUES (%s, %s, %s, %s) RETURNING *
            """,
            (requester_id, title, description, max_price_cents),
        )
        return cur.fetchone()


def browse_requests(status: str = "open") -> list[dict]:
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT r.*, u.full_name AS requester_name
            FROM requests r JOIN users u ON u.id = r.requester_id
            WHERE r.status = %s ORDER BY r.created_at DESC
            """,
            (status,),
        )
        return cur.fetchall()


def get_request(request_id: UUID) -> dict:
    with get_cursor() as cur:
        cur.execute("SELECT * FROM requests WHERE id = %s", (request_id,))
        row = cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Request not found")
    if row["restaurant_id"] is not None:
        row["items"] = ordering_svc.get_request_items(request_id)
    return row


def cancel_request(request_id: UUID, acting_user_id: UUID) -> dict:
    with get_cursor() as cur:
        cur.execute(
            "UPDATE requests SET status = 'cancelled' WHERE id = %s AND requester_id = %s AND status = 'open' RETURNING *",
            (request_id, acting_user_id),
        )
        row = cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Request not found, not yours, or not open")
    return row


def claim_for_transaction(cur, request_id: UUID) -> dict | None:
    """Atomically claims an open request (open -> accepted). Returns the
    request row if this call won the race, None if it was already taken.
    Called from within the transaction service's own DB transaction/cursor.
    """
    cur.execute(
        "UPDATE requests SET status = 'accepted' WHERE id = %s AND status = 'open' RETURNING *",
        (request_id,),
    )
    return cur.fetchone()


def mark_fulfilled(cur, request_id: UUID) -> None:
    """Called when the request's transaction completes."""
    cur.execute("UPDATE requests SET status = 'fulfilled' WHERE id = %s", (request_id,))


def mark_open(cur, request_id: UUID) -> None:
    cur.execute(
        "UPDATE requests SET status = 'open' WHERE id = %s AND status = 'accepted'", (request_id,)
    )
