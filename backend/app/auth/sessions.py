import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

from psycopg import Cursor

from ..config import settings


def create_session(cur: Cursor, user_id: UUID) -> dict:
    csrf_token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.session_ttl_hours)
    cur.execute(
        """
        INSERT INTO sessions (user_id, csrf_token, expires_at)
        VALUES (%s, %s, %s)
        RETURNING id, csrf_token, expires_at
        """,
        (user_id, csrf_token, expires_at),
    )
    return cur.fetchone()


def get_session_user(cur: Cursor, session_id: str) -> dict | None:
    cur.execute(
        """
        SELECT u.id, u.email, u.full_name, u.email_verified, u.is_admin, u.is_test_account,
               s.csrf_token
        FROM sessions s
        JOIN users u ON u.id = s.user_id
        WHERE s.id = %s AND s.expires_at > now()
        """,
        (session_id,),
    )
    return cur.fetchone()


def delete_session(cur: Cursor, session_id: str) -> None:
    cur.execute("DELETE FROM sessions WHERE id = %s", (session_id,))
