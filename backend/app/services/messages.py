from uuid import UUID

from fastapi import HTTPException

from ..db import get_cursor
from .notifications import notify


def _assert_party(cur, transaction_id: UUID, user_id: UUID) -> dict:
    cur.execute("SELECT * FROM transactions WHERE id = %s", (transaction_id,))
    txn = cur.fetchone()
    if txn is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if user_id not in (txn["buyer_id"], txn["seller_id"]):
        raise HTTPException(status_code=403, detail="Not a party to this transaction")
    return txn


def send_message(transaction_id: UUID, sender_id: UUID, body: str) -> dict:
    with get_cursor() as cur:
        txn = _assert_party(cur, transaction_id, sender_id)
        cur.execute(
            "INSERT INTO transaction_messages (transaction_id, sender_id, body) VALUES (%s, %s, %s) RETURNING *",
            (transaction_id, sender_id, body),
        )
        message = cur.fetchone()
        recipient = txn["seller_id"] if sender_id == txn["buyer_id"] else txn["buyer_id"]
        notify(cur, recipient, "new_message", {"transaction_id": str(transaction_id)})
    return message


def list_messages(transaction_id: UUID, user_id: UUID) -> list[dict]:
    with get_cursor() as cur:
        _assert_party(cur, transaction_id, user_id)
        cur.execute(
            "SELECT * FROM transaction_messages WHERE transaction_id = %s ORDER BY created_at ASC",
            (transaction_id,),
        )
        return cur.fetchall()
