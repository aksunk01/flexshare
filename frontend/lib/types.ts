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
