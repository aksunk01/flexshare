CREATE TABLE balance_reservations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    transaction_id UUID NOT NULL REFERENCES transactions(id) ON DELETE CASCADE,
    flex_points_cents BIGINT NOT NULL CHECK (flex_points_cents > 0),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'released', 'captured')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    released_at TIMESTAMPTZ,
    captured_at TIMESTAMPTZ
);

CREATE INDEX idx_balance_reservations_user_id ON balance_reservations(user_id);
CREATE INDEX idx_balance_reservations_transaction_id ON balance_reservations(transaction_id);
-- Only one active reservation per transaction at a time.
CREATE UNIQUE INDEX uq_balance_reservations_active_txn
    ON balance_reservations(transaction_id)
    WHERE status = 'active';

ALTER TABLE transactions
    ADD CONSTRAINT fk_transactions_reservation
    FOREIGN KEY (reservation_id) REFERENCES balance_reservations(id);

CREATE TABLE balance_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    change_type TEXT NOT NULL CHECK (change_type IN
        ('reservation_hold', 'reservation_release', 'deduction', 'manual_adjustment', 'seed')),
    flex_points_delta_cents BIGINT NOT NULL DEFAULT 0,
    balance_after JSONB NOT NULL,
    related_transaction_id UUID REFERENCES transactions(id),
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_balance_history_user_id ON balance_history(user_id);
