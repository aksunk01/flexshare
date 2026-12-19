from datetime import datetime, timezone

from fastapi import Cookie, Depends, Header, HTTPException, Response

from ..config import settings
from ..db import get_cursor
from .sessions import get_session_user


def set_session_cookies(response: Response, session_id: str, csrf_token: str, expires_at: datetime) -> None:
    max_age = max(int((expires_at - datetime.now(timezone.utc)).total_seconds()), 0)
    common = dict(max_age=max_age, samesite="lax", secure=settings.is_production, path="/")
    response.set_cookie(settings.session_cookie_name, session_id, httponly=True, **common)
    response.set_cookie(settings.csrf_cookie_name, csrf_token, httponly=False, **common)


def clear_session_cookies(response: Response) -> None:
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")


def get_current_user(
    session_id: str | None = Cookie(default=None, alias="flexshare_session"),
) -> dict:
    if not session_id:
        raise HTTPException(status_code=401, detail="Not authenticated")
    with get_cursor() as cur:
        user = get_session_user(cur, session_id)
    if not user:
        raise HTTPException(status_code=401, detail="Session expired or invalid")
    return user


def require_csrf(
    session_id: str | None = Cookie(default=None, alias="flexshare_session"),
    csrf_header: str | None = Header(default=None, alias="X-CSRF-Token"),
    user: dict = Depends(get_current_user),
) -> None:
    if not csrf_header or csrf_header != user["csrf_token"]:
        raise HTTPException(status_code=403, detail="Missing or invalid CSRF token")


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if not user["is_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


def require_dev_env() -> None:
    if not settings.is_development:
        raise HTTPException(status_code=404)
