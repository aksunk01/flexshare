-- reservation_id's FK to balance_reservations is added in 006, after that
-- table exists (balance_reservations also references this table).
CREATE TABLE transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    buyer_id UUID NOT NULL REFERENCES users(id),
    seller_id UUID NOT NULL REFERENCES users(id),
    listing_id UUID REFERENCES listings(id),
    request_id UUID REFERENCES requests(id),
    amount_cents BIGINT NOT NULL CHECK (amount_cents > 0),
    status TEXT NOT NULL DEFAULT 'accepted' CHECK (status IN ('accepted', 'placed', 'completed', 'cancelled', 'expired')),
    reservation_id UUID,
    accepted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    placed_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ,
    CHECK (listing_id IS NOT NULL OR request_id IS NOT NULL)
);

CREATE INDEX idx_transactions_buyer_id ON transactions(buyer_id);
CREATE INDEX idx_transactions_seller_id ON transactions(seller_id);
CREATE INDEX idx_transactions_status ON transactions(status);
