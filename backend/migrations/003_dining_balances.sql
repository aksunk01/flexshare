-- meal_swipes = NULL means an unlimited meal plan.
CREATE TABLE dining_balances (
    user_id UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    flex_points_cents BIGINT NOT NULL DEFAULT 0 CHECK (flex_points_cents >= 0),
    meal_swipes INTEGER CHECK (meal_swipes IS NULL OR meal_swipes >= 0),
    cardinal_cash_cents BIGINT NOT NULL DEFAULT 0 CHECK (cardinal_cash_cents >= 0),
    source TEXT NOT NULL DEFAULT 'mock' CHECK (source IN ('mock', 'grubhub')),
    simulate_unavailable BOOLEAN NOT NULL DEFAULT false,
    simulate_stale BOOLEAN NOT NULL DEFAULT false,
    simulate_insufficient_funds BOOLEAN NOT NULL DEFAULT false,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
