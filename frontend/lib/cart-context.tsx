"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import type { CartLine } from "@/lib/types";

type CartState = {
  restaurantId: string | null;
  restaurantName: string | null;
  lines: CartLine[];
};

const EMPTY_CART: CartState = { restaurantId: null, restaurantName: null, lines: [] };
const STORAGE_KEY = "flexshare_cart";

function readStoredCart(): CartState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as CartState) : EMPTY_CART;
  } catch {
    return EMPTY_CART;
  }
}

function writeStoredCart(cart: CartState) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(cart));
  } catch {
    // best-effort only; an in-progress cart is a convenience, not critical state
  }
}

type CartContextValue = {
  restaurantId: string | null;
  restaurantName: string | null;
  lines: CartLine[];
  totalCents: number;
  itemCount: number;
  startRestaurant: (restaurantId: string, restaurantName: string) => void;
  addLine: (line: CartLine) => void;
  updateQuantity: (index: number, quantity: number) => void;
  removeLine: (index: number) => void;
  clearCart: () => void;
};

const CartContext = createContext<CartContextValue | null>(null);

function lineTotalCents(line: CartLine): number {
  const optionsTotal = line.selectedOptions.reduce((sum, o) => sum + o.priceDeltaCents, 0);
  return (line.basePriceCents + optionsTotal) * line.quantity;
}

export function CartProvider({ children }: { children: ReactNode }) {
  const [cart, setCart] = useState<CartState>(EMPTY_CART);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    setCart(readStoredCart());
    setHydrated(true);
  }, []);

  useEffect(() => {
    if (hydrated) writeStoredCart(cart);
  }, [cart, hydrated]);

  const value: CartContextValue = {
    restaurantId: cart.restaurantId,
    restaurantName: cart.restaurantName,
    lines: cart.lines,
    totalCents: cart.lines.reduce((sum, l) => sum + lineTotalCents(l), 0),
    itemCount: cart.lines.reduce((sum, l) => sum + l.quantity, 0),
    startRestaurant: (restaurantId, restaurantName) =>
      setCart({ restaurantId, restaurantName, lines: [] }),
    addLine: (line) => setCart((c) => ({ ...c, lines: [...c.lines, line] })),
    updateQuantity: (index, quantity) =>
      setCart((c) => ({
        ...c,
        lines: c.lines.map((l, i) => (i === index ? { ...l, quantity } : l)),
      })),
    removeLine: (index) =>
      setCart((c) => ({ ...c, lines: c.lines.filter((_, i) => i !== index) })),
    clearCart: () => setCart(EMPTY_CART),
  };

  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}

export function useCart(): CartContextValue {
  const ctx = useContext(CartContext);
  if (!ctx) throw new Error("useCart must be used within CartProvider");
  return ctx;
}

export { lineTotalCents };
