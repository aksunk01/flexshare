"""Low-level balance row access shared by the transaction state machine and
the dev admin tools. Keeps the `dining_balances` row as the single source of
truth for the mock provider.
"""

from uuid import UUID

from psycopg import Cursor
from psycopg.types.json import Jsonb


def lock_balance_row(cur: Cursor, user_id: UUID) -> dict:
    """Row-lock a user's balance for the duration of the caller's transaction."""
    cur.execute("SELECT * FROM dining_balances WHERE user_id = %s FOR UPDATE", (user_id,))
    row = cur.fetchone()
    if row is None:
        raise ValueError(f"no dining balance row for user {user_id}")
    return row


def available_flex_points_cents(cur: Cursor, user_id: UUID, balance_row: dict) -> int:
    """Flex points not already held by an active reservation."""
    if balance_row["simulate_insufficient_funds"]:
        return 0
    cur.execute(
        """
        SELECT COALESCE(SUM(flex_points_cents), 0) AS held
        FROM balance_reservations WHERE user_id = %s AND status = 'active'
        """,
        (user_id,),
    )
    held = cur.fetchone()["held"]
    return balance_row["flex_points_cents"] - held


def record_history(
    cur: Cursor,
    user_id: UUID,
    change_type: str,
    flex_points_delta_cents: int,
    balance_after: dict,
    related_transaction_id: UUID | None = None,
    note: str | None = None,
) -> None:
    cur.execute(
        """
        INSERT INTO balance_history
            (user_id, change_type, flex_points_delta_cents, balance_after, related_transaction_id, note)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (user_id, change_type, flex_points_delta_cents, Jsonb(balance_after), related_transaction_id, note),
    )
