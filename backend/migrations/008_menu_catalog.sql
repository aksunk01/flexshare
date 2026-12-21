CREATE TABLE restaurants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    external_id TEXT UNIQUE,
    name TEXT NOT NULL,
    image_url TEXT,
    location TEXT NOT NULL DEFAULT '',
    hours_text TEXT NOT NULL DEFAULT '',
    is_open BOOLEAN,
    payment_methods TEXT[] NOT NULL DEFAULT '{}',
    source TEXT NOT NULL DEFAULT 'mock' CHECK (source IN ('mock', 'grubhub')),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE menu_categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    restaurant_id UUID NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    sort_order INT NOT NULL DEFAULT 0
);

CREATE INDEX idx_menu_categories_restaurant_id ON menu_categories(restaurant_id);

CREATE TABLE menu_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    restaurant_id UUID NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    category_id UUID NOT NULL REFERENCES menu_categories(id) ON DELETE CASCADE,
    external_id TEXT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    price_cents BIGINT NOT NULL CHECK (price_cents >= 0),
    image_url TEXT,
    is_available BOOLEAN NOT NULL DEFAULT true,
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_menu_items_restaurant_id ON menu_items(restaurant_id);
CREATE INDEX idx_menu_items_category_id ON menu_items(category_id);

CREATE TABLE menu_customization_groups (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    menu_item_id UUID NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    is_required BOOLEAN NOT NULL DEFAULT false,
    min_select INT NOT NULL DEFAULT 0,
    max_select INT NOT NULL DEFAULT 1,
    sort_order INT NOT NULL DEFAULT 0
);

CREATE INDEX idx_menu_customization_groups_menu_item_id ON menu_customization_groups(menu_item_id);

CREATE TABLE menu_customization_options (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    group_id UUID NOT NULL REFERENCES menu_customization_groups(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    price_delta_cents BIGINT NOT NULL DEFAULT 0,
    is_available BOOLEAN NOT NULL DEFAULT true
);

CREATE INDEX idx_menu_customization_options_group_id ON menu_customization_options(group_id);

-- Single-row settings table (dev-only toggle for simulating a provider outage),
-- same spirit as dining_balances' simulate_unavailable but global, since the
-- menu catalog has no per-user concept.
CREATE TABLE menu_provider_state (
    singleton BOOLEAN PRIMARY KEY DEFAULT true CHECK (singleton),
    simulate_unavailable BOOLEAN NOT NULL DEFAULT false
);

INSERT INTO menu_provider_state (singleton) VALUES (true);

ALTER TABLE requests
    ADD COLUMN restaurant_id UUID REFERENCES restaurants(id) ON DELETE SET NULL,
    ADD COLUMN restaurant_name TEXT,
    ADD COLUMN estimated_total_cents BIGINT,
    ADD COLUMN pickup_time TIMESTAMPTZ;

CREATE TABLE request_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id UUID NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
    menu_item_id UUID REFERENCES menu_items(id) ON DELETE SET NULL,
    item_name TEXT NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    base_price_cents BIGINT NOT NULL,
    special_instructions TEXT NOT NULL DEFAULT '',
    line_total_cents BIGINT NOT NULL
);

CREATE INDEX idx_request_items_request_id ON request_items(request_id);

CREATE TABLE request_item_customizations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_item_id UUID NOT NULL REFERENCES request_items(id) ON DELETE CASCADE,
    group_name TEXT NOT NULL,
    option_name TEXT NOT NULL,
    price_delta_cents BIGINT NOT NULL DEFAULT 0
);

CREATE INDEX idx_request_item_customizations_request_item_id ON request_item_customizations(request_item_id);
