from app import seed
from app.db import get_cursor
from app.services import listings as listings_svc
from app.services import transactions as txn_svc


def _flex_cents(user_id) -> int:
    with get_cursor() as cur:
        cur.execute("SELECT flex_points_cents FROM dining_balances WHERE user_id = %s", (user_id,))
        return cur.fetchone()["flex_points_cents"]


def test_rerunning_seed_does_not_reset_balances_changed_by_real_activity():
    ids = seed.seed_accounts()
    seed.seed_marketplace(ids)

    jordan = ids["jordan@example.test"]
    balance_after_seed = _flex_cents(jordan)

    # Simulate a real transaction moving Jordan's balance further.
    buyer = seed.seed_accounts()["riley@example.test"]
    listing = listings_svc.create_listing(jordan, "extra test listing", "", price_cents=500)
    txn = txn_svc.accept_from_listing(buyer, listing["id"])
    txn_svc.mark_placed(txn["id"], jordan)
    balance_after_real_activity = _flex_cents(jordan)
    assert balance_after_real_activity == balance_after_seed - 500

    # Rerunning the seed entrypoint (as a developer would on restart) must
    # not reset Jordan's balance back to the pristine seeded value.
    seed.run()
    assert _flex_cents(jordan) == balance_after_real_activity
