"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { RequireAuth } from "@/components/require-auth";
import { Dialog } from "@/components/ui/dialog";
import { api } from "@/lib/api";
import { useCart } from "@/lib/cart-context";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import type { Restaurant } from "@/lib/types";

export default function NewRequestPage() {
  const router = useRouter();
  const cart = useCart();
  const [search, setSearch] = useState("");
  const [pendingRestaurant, setPendingRestaurant] = useState<Restaurant | null>(null);

  const { data: restaurants, isLoading } = useQuery<Restaurant[]>({
    queryKey: ["restaurants"],
    queryFn: () => api.get("/restaurants"),
  });

  const filtered = restaurants?.filter((r) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return r.name.toLowerCase().includes(q) || r.location.toLowerCase().includes(q);
  });

  function goToRestaurant(restaurant: Restaurant) {
    cart.startRestaurant(restaurant.id, restaurant.name);
    router.push(`/requests/new/${restaurant.id}`);
  }

  function selectRestaurant(restaurant: Restaurant) {
    if (cart.restaurantId && cart.restaurantId !== restaurant.id && cart.lines.length > 0) {
      setPendingRestaurant(restaurant);
      return;
    }
    goToRestaurant(restaurant);
  }

  return (
    <RequireAuth>
      {() => (
        <div className="flex flex-col gap-4">
          <div>
            <h1 className="text-lg font-semibold">Order from campus restaurants</h1>
            <p className="text-sm text-muted-foreground">
              Pick a restaurant, build your order, and publish it as a request for someone to cover.
            </p>
          </div>
          <Input
            placeholder="Search restaurants or locations..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          {isLoading && <p className="text-sm text-muted-foreground">Loading restaurants...</p>}
          {!isLoading && !filtered?.length && (
            <p className="text-sm text-muted-foreground">No restaurants match your search.</p>
          )}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {filtered?.map((r) => (
              <Card key={r.id} className="cursor-pointer hover:bg-muted" onClick={() => selectRestaurant(r)}>
                <CardHeader>
                  <CardTitle className="flex items-center justify-between gap-2">
                    <span>{r.name}</span>
                    {r.source === "mock" && <Badge>Simulated catalog</Badge>}
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p>{r.location}</p>
                  <p className="text-xs text-muted-foreground">{r.hours_text}</p>
                  <div className="mt-2 flex items-center gap-2">
                    <Badge className={r.is_open ? "bg-primary/10 text-primary" : ""}>
                      {r.is_open === null ? "Hours unknown" : r.is_open ? "Open" : "Closed"}
                    </Badge>
                    {r.is_stale && <Badge>Showing cached data from {new Date(r.last_synced_at).toLocaleTimeString()}</Badge>}
                  </div>
                  {r.payment_methods.length > 0 && (
                    <p className="mt-2 text-xs text-muted-foreground">
                      Accepts: {r.payment_methods.join(", ")}
                    </p>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>

          <Dialog
            open={pendingRestaurant !== null}
            onClose={() => setPendingRestaurant(null)}
            title="Switch restaurants?"
          >
            <p className="text-sm text-muted-foreground">
              Your cart has items from {cart.restaurantName}. Switching to {pendingRestaurant?.name} will clear it
              since a request can only come from one restaurant.
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button
                className="text-sm text-muted-foreground hover:text-foreground"
                onClick={() => setPendingRestaurant(null)}
              >
                Cancel
              </button>
              <button
                onClick={() => pendingRestaurant && goToRestaurant(pendingRestaurant)}
                className="rounded-md bg-primary px-3 py-1.5 text-sm text-primary-foreground"
              >
                Switch and clear cart
              </button>
            </div>
          </Dialog>
        </div>
      )}
    </RequireAuth>
  );
}
