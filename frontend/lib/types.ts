export type User = {
  id: string;
  email: string;
  full_name: string;
  email_verified: boolean;
  is_admin: boolean;
};

export type Balances = {
  flex_points_cents: number;
  meal_swipes: number | null; // null = unlimited
  cardinal_cash_cents: number;
  source: "mock" | "grubhub";
  as_of: string;
  is_stale: boolean;
};

export type Listing = {
  id: string;
  seller_id: string;
  seller_name?: string;
  title: string;
  description: string;
  price_cents: number;
  status: "active" | "cancelled" | "fulfilled";
  created_at: string;
};

export type RequestItemCustomization = {
  group_name: string;
  option_name: string;
  price_delta_cents: number;
};

export type RequestItem = {
  id: string;
  request_id: string;
  menu_item_id: string | null;
  item_name: string;
  quantity: number;
  base_price_cents: number;
  special_instructions: string;
  line_total_cents: number;
  customizations: RequestItemCustomization[];
};

export type MealRequest = {
  id: string;
  requester_id: string;
  requester_name?: string;
  title: string;
  description: string;
  max_price_cents: number;
  status: "open" | "accepted" | "fulfilled" | "cancelled" | "expired";
  created_at: string;
  expires_at: string | null;
  restaurant_id: string | null;
  restaurant_name: string | null;
  estimated_total_cents: number | null;
  pickup_time: string | null;
  items?: RequestItem[];
};

export type Transaction = {
  id: string;
  buyer_id: string;
  seller_id: string;
  listing_id: string | null;
  request_id: string | null;
  amount_cents: number;
  status: "accepted" | "placed" | "completed" | "cancelled" | "expired";
  reservation_id: string | null;
  accepted_at: string;
  placed_at: string | null;
  completed_at: string | null;
  cancelled_at: string | null;
  request_items?: RequestItem[];
};

export type TransactionMessage = {
  id: string;
  transaction_id: string;
  sender_id: string;
  body: string;
  created_at: string;
};

export type Notification = {
  id: string;
  user_id: string;
  type: string;
  payload: Record<string, unknown>;
  read_at: string | null;
  created_at: string;
};

export type CustomizationOption = {
  id: string;
  name: string;
  price_delta_cents: number;
  is_available: boolean;
};

export type CustomizationGroup = {
  id: string;
  name: string;
  is_required: boolean;
  min_select: number;
  max_select: number;
  options: CustomizationOption[];
};

export type MenuItem = {
  id: string;
  category_id: string;
  name: string;
  description: string;
  price_cents: number;
  image_url: string | null;
  is_available: boolean;
  customization_groups: CustomizationGroup[];
};

export type MenuCategory = {
  id: string;
  name: string;
  sort_order: number;
  items: MenuItem[];
};

export type Restaurant = {
  id: string;
  name: string;
  image_url: string | null;
  location: string;
  hours_text: string;
  is_open: boolean | null;
  payment_methods: string[];
  source: "mock" | "grubhub";
  is_stale: boolean;
  last_synced_at: string;
};

export type Menu = {
  restaurant: Restaurant;
  categories: MenuCategory[];
};

export type CartSelectedOption = {
  groupId: string;
  optionId: string;
  name: string;
  priceDeltaCents: number;
};

export type CartLine = {
  menuItemId: string;
  name: string;
  basePriceCents: number;
  quantity: number;
  selectedOptions: CartSelectedOption[];
  specialInstructions: string;
};

export type DevAccount = {
  id: string;
  email: string;
  full_name: string;
  is_admin: boolean;
  flex_points_cents: number;
  meal_swipes: number | null;
  cardinal_cash_cents: number;
  simulate_unavailable: boolean;
  simulate_stale: boolean;
  simulate_insufficient_funds: boolean;
};
