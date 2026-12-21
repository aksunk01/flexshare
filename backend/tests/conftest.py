import pytest

from app.db import get_cursor
from app.migrate import run_migrations


@pytest.fixture(scope="session", autouse=True)
def _migrated():
    run_migrations()


@pytest.fixture(autouse=True)
def _clean_db():
    """Tests run against a real (disposable) Postgres; start each test from
    a clean slate rather than trying to roll back across the several
    independent DB transactions the service layer opens per test.
    """
    with get_cursor() as cur:
        cur.execute(
            "TRUNCATE reviews, notifications, transaction_messages, balance_history, "
            "balance_reservations, transactions, listings, requests, dining_balances, "
            "email_verification_tokens, sessions, users, restaurants RESTART IDENTITY CASCADE"
        )
        cur.execute("UPDATE menu_provider_state SET simulate_unavailable = false")
    yield


@pytest.fixture
def make_user():
    def _make(email: str, flex_cents: int = 0, meal_swipes: int | None = 0, cash_cents: int = 0):
        with get_cursor() as cur:
            cur.execute(
                "INSERT INTO users (email, password_hash, full_name, email_verified, is_test_account) "
                "VALUES (%s, 'unused', %s, true, true) RETURNING id",
                (email, email),
            )
            user_id = cur.fetchone()["id"]
            cur.execute(
                "INSERT INTO dining_balances (user_id, flex_points_cents, meal_swipes, cardinal_cash_cents) "
                "VALUES (%s, %s, %s, %s)",
                (user_id, flex_cents, meal_swipes, cash_cents),
            )
        return user_id

    return _make
