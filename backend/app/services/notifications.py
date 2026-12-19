from uuid import UUID

from psycopg import Cursor
from psycopg.types.json import Jsonb

from ..db import get_cursor


def notify(cur: Cursor, user_id: UUID, type_: str, payload: dict) -> None:
    """Insert a notification row. Takes the caller's cursor so it joins the
    same DB transaction as the state change that triggered it.
    """
    cur.execute(
        "INSERT INTO notifications (user_id, type, payload) VALUES (%s, %s, %s)",
        (user_id, type_, Jsonb(payload)),
    )


def list_for_user(user_id: UUID) -> list[dict]:
    with get_cursor() as cur:
        cur.execute(
            "SELECT * FROM notifications WHERE user_id = %s ORDER BY created_at DESC LIMIT 100",
            (user_id,),
        )
        return cur.fetchall()


def mark_read(user_id: UUID, notification_id: UUID) -> dict | None:
    with get_cursor() as cur:
        cur.execute(
            "UPDATE notifications SET read_at = now() WHERE id = %s AND user_id = %s RETURNING *",
            (notification_id, user_id),
        )
        return cur.fetchone()
