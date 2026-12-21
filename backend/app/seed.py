"""Idempotent dev seed data: 8 fixed test accounts + marketplace demo data.

Account upserts (by email) always run and are safe to repeat. Marketplace
demo data (listings/requests/transactions/messages/reviews) is only created
once -- skipped if the `listings` table is already non-empty -- so reruns
don't pile up duplicates. `reset_and_seed()` truncates everything first, so
a dev "reset to initial seeded state" always gets a full, fresh reseed.

Refuses to run against a production environment.
"""

import logging
from uuid import UUID

from .auth.hashing import hash_password
from .config import settings
from .db import get_cursor
from .menu import catalog_data
from .services import listings as listings_svc
from .services import messages as messages_svc
from .services import requests as requests_svc
from .services import reviews as reviews_svc
from .services import transactions as txn_svc

logger = logging.getLogger("flexshare.seed")

TEST_PASSWORD = "FlexShareTest123!"

# (full_name, email, flex_points_cents, meal_swipes [None = unlimited], cardinal_cash_cents, is_admin)
TEST_ACCOUNTS = [
    ("Alex Morgan", "alex@example.test", 45000, 35, 2500, False),
    ("Jordan Smith", "jordan@example.test", 27550, 20, 1000, False),
    ("Taylor Brown", "taylor@example.test", 12575, 10, 0, False),
    ("Casey Wilson", "casey@example.test", 5000, 5, 500, False),
    ("Riley Davis", "riley@example.test", 0, 0, 0, False),
    ("Jamie Miller", "jamie@example.test", 850, 1, 0, False),
    ("Cameron Lee", "cameron@example.test", 17500, None, 1500, False),
    ("Admin", "admin@example.test", 0, 0, 0, True),
]


def _upsert_account(cur, full_name: str, email: str, is_admin: bool, password_hash: str) -> UUID:
    cur.execute(
        """
        INSERT INTO users (email, password_hash, full_name, email_verified, is_admin, is_test_account)
        VALUES (%s, %s, %s, true, %s, true)
        ON CONFLICT (email) DO UPDATE SET
            full_name = EXCLUDED.full_name, is_admin = EXCLUDED.is_admin, password_hash = EXCLUDED.password_hash
        RETURNING id
        """,
        (email, password_hash, full_name, is_admin),
    )
    return cur.fetchone()["id"]


def _upsert_balance(cur, user_id: UUID, flex_cents: int, meal_swipes: int | None, cash_cents: int) -> None:
    """Insert-only: on conflict, do nothing. A rerun of the account upsert
    must never reset balances that real transactions have since changed --
    only a full reset_and_seed() (which truncates first) gets fresh values.
    """
    cur.execute(
        """
        INSERT INTO dining_balances (user_id, flex_points_cents, meal_swipes, cardinal_cash_cents)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (user_id) DO NOTHING
        """,
        (user_id, flex_cents, meal_swipes, cash_cents),
    )


def seed_accounts() -> dict[str, UUID]:
    password_hash = hash_password(TEST_PASSWORD)
    ids: dict[str, UUID] = {}
    with get_cursor() as cur:
        for full_name, email, flex_cents, meal_swipes, cash_cents, is_admin in TEST_ACCOUNTS:
            user_id = _upsert_account(cur, full_name, email, is_admin, password_hash)
            _upsert_balance(cur, user_id, flex_cents, meal_swipes, cash_cents)
            ids[email] = user_id
    return ids


def seed_menu_catalog() -> None:
    """Idempotent upsert of the mock restaurant/menu catalog (see
    app/menu/catalog_data.py), by external_id -- safe to rerun."""
    with get_cursor() as cur:
        for restaurant in catalog_data.CATALOG:
            catalog_data.upsert_restaurant(cur, restaurant)


def _marketplace_already_seeded() -> bool:
    with get_cursor() as cur:
        cur.execute("SELECT count(*) AS n FROM listings")
        return cur.fetchone()["n"] > 0


def seed_marketplace(ids: dict[str, UUID]) -> None:
    if _marketplace_already_seeded():
        logger.info("marketplace already seeded, skipping")
        return

    alex, jordan, taylor, casey, riley, jamie, cameron, admin = (
        ids["alex@example.test"], ids["jordan@example.test"], ids["taylor@example.test"],
        ids["casey@example.test"], ids["riley@example.test"], ids["jamie@example.test"],
        ids["cameron@example.test"], ids["admin@example.test"],
    )

    # 5 listings that stay active/unclaimed, for browsing.
    for seller, title, price_cents in [
        (jordan, "Cover a $7.50 retail meal", 750),
        (alex, "Cover up to $15 of a Grubhub order", 1500),
        (taylor, "Cover an $8 meal", 800),
        (cameron, "Cover a $12 order (unlimited plan, Flex Points to spare)", 1200),
        (casey, "Cover a $5 snack", 500),
    ]:
        listings_svc.create_listing(seller, title, "I'll place the order with my Flex Points; Venmo me back.", price_cents)

    # 8 requests that stay open/unclaimed, for browsing.
    for requester, title, max_price_cents in [
        (riley, "Need dinner covered, ~$10", 1000),
        (riley, "Need a snack covered, ~$5", 500),
        (jamie, "Need breakfast covered, ~$7.75", 775),
        (jamie, "Need a coffee order covered, ~$4", 400),
        (casey, "Need lunch covered, ~$9", 900),
        (taylor, "Need dinner covered this one time, ~$11", 1100),
        (admin, "Testing: need ~$5 covered", 500),
        (admin, "Testing: need ~$2 covered", 200),
    ]:
        requests_svc.create_request(requester, title, "Will pay back via Venmo once delivered.", max_price_cents)

    # Listings consumed into transactions (not part of the 5 active above).
    cl1 = listings_svc.create_listing(jordan, "Cover a $10.75 dinner order", "", 1075)
    cl2 = listings_svc.create_listing(alex, "Cover a $2 coffee", "", 200)
    cl3 = listings_svc.create_listing(taylor, "Cover a $4 smoothie", "", 400)

    # Requests consumed into transactions (not part of the 8 open above).
    cr1 = requests_svc.create_request(riley, "Need groceries covered, ~$6", "", 600)
    cr2 = requests_svc.create_request(jamie, "Need a late-night snack, ~$3", "", 300)
    cr3 = requests_svc.create_request(casey, "Need breakfast covered, ~$5", "", 500)
    cr4 = requests_svc.create_request(jamie, "Need dinner covered, ~$9", "", 900)
    cr5 = requests_svc.create_request(riley, "Need a meal covered, ~$8", "", 800)

    # 3 accepted transactions, left with an active reservation (unresolved).
    accepted_1 = txn_svc.accept_from_request(jordan, cr1["id"])
    txn_svc.accept_from_request(cameron, cr2["id"])
    txn_svc.accept_from_request(alex, cr3["id"])

    messages_svc.send_message(accepted_1["id"], riley, "Can you grab this today?")
    messages_svc.send_message(accepted_1["id"], jordan, "Yes, heading there now!")

    # 3 completed transactions (placed -> completed, deduction applied), each reviewed.
    completed = [
        txn_svc.accept_from_listing(admin, cl1["id"]),
        txn_svc.accept_from_listing(jamie, cl3["id"]),
        txn_svc.accept_from_request(taylor, cr4["id"]),
    ]
    for txn in completed:
        txn_svc.mark_placed(txn["id"], txn["seller_id"])
        txn = txn_svc.complete_transaction(txn["id"], txn["buyer_id"])
        reviews_svc.create_review(txn["id"], txn["buyer_id"], 5, "Smooth transaction, thanks!")

    # 2 cancelled transactions (released reservation, no balance change).
    cancelled_listing_txn = txn_svc.accept_from_listing(admin, cl2["id"])
    txn_svc.cancel_transaction(cancelled_listing_txn["id"], admin)

    cancelled_request_txn = txn_svc.accept_from_request(casey, cr5["id"])
    txn_svc.cancel_transaction(cancelled_request_txn["id"], riley)


def run() -> None:
    if settings.is_production:
        raise RuntimeError("Refusing to seed a production environment")
    ids = seed_accounts()
    seed_menu_catalog()
    seed_marketplace(ids)
    logger.info("seed complete: %d accounts", len(ids))


def reset_and_seed() -> None:
    if settings.is_production:
        raise RuntimeError("Refusing to reset a production environment")
    with get_cursor() as cur:
        cur.execute(
            "TRUNCATE reviews, notifications, transaction_messages, balance_history, "
            "balance_reservations, transactions, listings, requests, dining_balances, "
            "email_verification_tokens, sessions, users, restaurants RESTART IDENTITY CASCADE"
        )
    run()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run()
