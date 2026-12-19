import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel, EmailStr

from ..auth.deps import clear_session_cookies, get_current_user, set_session_cookies
from ..auth.hashing import hash_password, verify_password
from ..auth.sessions import create_session, delete_session
from ..config import settings
from ..db import get_cursor
from ..mailer import send_verification_email

router = APIRouter(prefix="/auth", tags=["auth"])


class SignupRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str


class LoginRequest(BaseModel):
    # Plain str, not EmailStr: seeded test accounts use the reserved
    # @example.test domain (RFC 2606), which EmailStr's special-use-domain
    # check rejects. A malformed email here just fails the DB lookup below
    # with the same generic 401 as a wrong password -- no need to validate
    # the shape of a value we're about to look up, not deliver mail to.
    email: str
    password: str


class VerifyEmailRequest(BaseModel):
    token: str


def _public_user(user: dict) -> dict:
    return {
        "id": str(user["id"]),
        "email": user["email"],
        "full_name": user["full_name"],
        "email_verified": user["email_verified"],
        "is_admin": user["is_admin"],
    }


@router.post("/signup")
def signup(body: SignupRequest):
    if len(body.password) < 8:
        raise HTTPException(status_code=422, detail="Password must be at least 8 characters")

    password_hash = hash_password(body.password)
    with get_cursor() as cur:
        cur.execute("SELECT id FROM users WHERE email = %s", (body.email,))
        if cur.fetchone():
            raise HTTPException(status_code=409, detail="An account with this email already exists")

        cur.execute(
            """
            INSERT INTO users (email, password_hash, full_name, email_verified)
            VALUES (%s, %s, %s, false)
            RETURNING id, email, full_name, email_verified, is_admin, is_test_account
            """,
            (body.email, password_hash, body.full_name),
        )
        user = cur.fetchone()

        cur.execute(
            "INSERT INTO dining_balances (user_id, flex_points_cents, meal_swipes, cardinal_cash_cents) VALUES (%s, 0, 0, 0)",
            (user["id"],),
        )

        token = secrets.token_urlsafe(32)
        cur.execute(
            "INSERT INTO email_verification_tokens (user_id, token, expires_at) VALUES (%s, %s, %s)",
            (user["id"], token, datetime.now(timezone.utc) + timedelta(hours=48)),
        )

    send_verification_email(body.email, token)
    return {"status": "signed_up", "user": _public_user(user)}


@router.post("/verify-email")
def verify_email(body: VerifyEmailRequest):
    with get_cursor() as cur:
        cur.execute(
            "SELECT * FROM email_verification_tokens WHERE token = %s AND used_at IS NULL AND expires_at > now()",
            (body.token,),
        )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=400, detail="Invalid or expired verification token")
        cur.execute("UPDATE users SET email_verified = true WHERE id = %s", (row["user_id"],))
        cur.execute("UPDATE email_verification_tokens SET used_at = now() WHERE id = %s", (row["id"],))
    return {"status": "verified"}


@router.post("/login")
def login(body: LoginRequest, response: Response):
    with get_cursor() as cur:
        cur.execute(
            "SELECT id, email, full_name, email_verified, is_admin, is_test_account, password_hash FROM users WHERE email = %s",
            (body.email,),
        )
        user = cur.fetchone()
        if user is None or not verify_password(user["password_hash"], body.password):
            raise HTTPException(status_code=401, detail="Invalid email or password")

        session = create_session(cur, user["id"])

    set_session_cookies(response, str(session["id"]), session["csrf_token"], session["expires_at"])
    return {"status": "authenticated", "user": _public_user(user)}


@router.post("/logout")
def logout(
    response: Response,
    user: dict = Depends(get_current_user),
    session_id: str | None = Cookie(default=None, alias="flexshare_session"),
):
    if session_id:
        with get_cursor() as cur:
            delete_session(cur, session_id)
    clear_session_cookies(response)
    return {"status": "logged_out"}


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {"user": _public_user(user)}
