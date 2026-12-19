from uuid import UUID

import psycopg
from fastapi import HTTPException

from ..db import get_cursor


def create_review(transaction_id: UUID, reviewer_id: UUID, rating: int, body: str) -> dict:
    with get_cursor() as cur:
        cur.execute("SELECT * FROM transactions WHERE id = %s", (transaction_id,))
        txn = cur.fetchone()
        if txn is None:
            raise HTTPException(status_code=404, detail="Transaction not found")
        if reviewer_id not in (txn["buyer_id"], txn["seller_id"]):
            raise HTTPException(status_code=403, detail="Not a party to this transaction")
        if txn["status"] != "completed":
            raise HTTPException(status_code=422, detail="Can only review a completed transaction")

        reviewee_id = txn["seller_id"] if reviewer_id == txn["buyer_id"] else txn["buyer_id"]
        try:
            cur.execute(
                """
                INSERT INTO reviews (transaction_id, reviewer_id, reviewee_id, rating, body)
                VALUES (%s, %s, %s, %s, %s) RETURNING *
                """,
                (transaction_id, reviewer_id, reviewee_id, rating, body),
            )
        except psycopg.errors.UniqueViolation:
            raise HTTPException(status_code=409, detail="Already reviewed this transaction")
        return cur.fetchone()


def list_for_user(reviewee_id: UUID) -> list[dict]:
    with get_cursor() as cur:
        cur.execute(
            "SELECT * FROM reviews WHERE reviewee_id = %s ORDER BY created_at DESC", (reviewee_id,)
        )
        return cur.fetchall()
