"use client";

import { useEffect, useMemo, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";
import { useCart } from "@/lib/cart-context";
import { formatCents } from "@/lib/hooks";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import type { CartSelectedOption, Menu, MenuItem } from "@/lib/types";

function customizeTotalCents(item: MenuItem, quantity: number, selections: Record<string, string[]>): number {
  let delta = 0;
  for (const group of item.customization_groups) {
    for (const optionId of selections[group.id] ?? []) {
      const option = group.options.find((o) => o.id === optionId);
      if (option) delta += option.price_delta_cents;
    }
  }
  return (item.price_cents + delta) * quantity;
}

function ItemCustomizeDialog({
  item,
  onClose,
  onAdd,
}: {
  item: MenuItem;
  onClose: () => void;
  onAdd: (line: { selections: Record<string, string[]>; quantity: number; specialInstructions: string }) => void;
}) {
  const [selections, setSelections] = useState<Record<string, string[]>>({});
  const [quantity, setQuantity] = useState(1);
  const [specialInstructions, setSpecialInstructions] = useState("");

  function toggleOption(groupId: string, optionId: string, maxSelect: number) {
    setSelections((prev) => {
      const current = prev[groupId] ?? [];
      if (maxSelect === 1) {
        return { ...prev, [groupId]: current[0] === optionId ? [] : [optionId] };
      }
      if (current.includes(optionId)) {
        return { ...prev, [groupId]: current.filter((id) => id !== optionId) };
      }
      if (current.length >= maxSelect) return prev;
      return { ...prev, [groupId]: [...current, optionId] };
    });
  }

  const isValid = item.customization_groups.every((group) => {
    const chosen = (selections[group.id] ?? []).length;
    return chosen >= group.min_select && chosen <= group.max_select;
  });

  return (
    <Dialog open onClose={onClose} title={item.name}>
      <p className="text-sm text-muted-foreground">{item.description}</p>
      <div className="mt-3 flex flex-col gap-4">
        {item.customization_groups.map((group) => (
          <div key={group.id}>
            <p className="text-sm font-medium">
              {group.name}
              {group.is_required && <span className="text-destructive"> *</span>}
              <span className="ml-1 text-xs font-normal text-muted-foreground">
                (choose {group.min_select === group.max_select ? group.min_select : `${group.min_select}-${group.max_select}`})
              </span>
            </p>
            <div className="mt-1 flex flex-col gap-1">
              {group.options.map((option) => {
                const checked = (selections[group.id] ?? []).includes(option.id);
                return (
                  <label
                    key={option.id}
                    className={`flex items-center justify-between rounded-md border border-border px-2 py-1.5 text-sm ${
                      option.is_available ? "cursor-pointer" : "cursor-not-allowed opacity-50"
                    }`}
                  >
                    <span className="flex items-center gap-2">
                      <input
                        type={group.max_select === 1 ? "radio" : "checkbox"}
                        name={group.id}
                        checked={checked}
                        disabled={!option.is_available}
                        onChange={() => toggleOption(group.id, option.id, group.max_select)}
                      />
                      {option.name}
                    </span>
                    {option.price_delta_cents !== 0 && (
                      <span className="text-muted-foreground">
                        {option.price_delta_cents > 0 ? "+" : ""}
                        {formatCents(option.price_delta_cents)}
                      </span>
                    )}
                  </label>
                );
              })}
            </div>
          </div>
        ))}
        <div>
          <p className="text-sm font-medium">Quantity</p>
          <div className="mt-1 flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => setQuantity((q) => Math.max(1, q - 1))}>
              -
            </Button>
            <span>{quantity}</span>
            <Button variant="outline" size="sm" onClick={() => setQuantity((q) => q + 1)}>
              +
            </Button>
          </div>
        </div>
        <Textarea
          placeholder="Special instructions (optional)"
          value={specialInstructions}
          onChange={(e) => setSpecialInstructions(e.target.value)}
        />
        <Button
          disabled={!isValid}
          onClick={() => onAdd({ selections, quantity, specialInstructions })}
        >
          Add to cart - {formatCents(customizeTotalCents(item, quantity, selections))}
        </Button>
      </div>
    </Dialog>
  );
}

export default function RestaurantMenuPage() {
  const { restaurantId } = useParams<{ restaurantId: string }>();
  const router = useRouter();
  const cart = useCart();
  const [search, setSearch] = useState("");
  const [activeItem, setActiveItem] = useState<MenuItem | null>(null);

  const { data: menu, isLoading } = useQuery<Menu>({
    queryKey: ["restaurants", restaurantId, "menu"],
    queryFn: () => api.get(`/restaurants/${restaurantId}/menu`),
  });

  const filteredCategories = useMemo(() => {
    if (!menu) return [];
    const q = search.trim().toLowerCase();
    if (!q) return menu.categories;
    return menu.categories
      .map((cat) => ({ ...cat, items: cat.items.filter((i) => i.name.toLowerCase().includes(q)) }))
      .filter((cat) => cat.items.length > 0);
  }, [menu, search]);

  function handleAddItem(item: MenuItem) {
    if (item.customization_groups.length === 0) {
      cart.addLine({
        menuItemId: item.id,
        name: item.name,
        basePriceCents: item.price_cents,
        quantity: 1,
        selectedOptions: [],
        specialInstructions: "",
      });
      return;
    }
    setActiveItem(item);
  }

  useEffect(() => {
    if (menu && cart.restaurantId !== restaurantId) {
      cart.startRestaurant(restaurantId, menu.restaurant.name);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [menu, restaurantId]);

  if (isLoading || !menu) return <p className="text-sm text-muted-foreground">Loading menu...</p>;

  return (
    <RequireAuth>
      {() => (
        <div className="flex flex-col gap-4 pb-20 sm:flex-row sm:items-start sm:gap-6 sm:pb-0">
          <div className="flex-1">
            <button
              className="mb-2 text-sm text-muted-foreground hover:text-foreground"
              onClick={() => router.push("/requests/new")}
            >
              ← Back to restaurants
            </button>
            <h1 className="text-lg font-semibold">{menu.restaurant.name}</h1>
            <p className="text-sm text-muted-foreground">{menu.restaurant.location}</p>
            <Input
              className="mt-3"
              placeholder="Search this menu..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <div className="mt-4 flex flex-col gap-4">
              {filteredCategories.map((category) => (
                <div key={category.id}>
                  <h2 className="mb-2 font-medium">{category.name}</h2>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    {category.items.map((item) => (
                      <Card key={item.id} className={!item.is_available ? "opacity-50" : ""}>
                        <CardContent className="flex h-full flex-col justify-between gap-3 py-3">
                          <div>
                            <p className="font-medium text-foreground">{item.name}</p>
                            <p className="text-xs text-muted-foreground">{item.description}</p>
                            <p className="mt-1 text-sm">{formatCents(item.price_cents)}</p>
                            {!item.is_available && <Badge>Unavailable</Badge>}
                          </div>
                          <Button
                            size="sm"
                            disabled={!item.is_available}
                            onClick={() => handleAddItem(item)}
                            aria-label={`Add ${item.name}`}
                          >
                            Add
                          </Button>
                        </CardContent>
                      </Card>
                    ))}
                  </div>
                </div>
              ))}
              {filteredCategories.length === 0 && (
                <p className="text-sm text-muted-foreground">No items match your search.</p>
              )}
            </div>
          </div>

          <div className="hidden w-64 shrink-0 sm:sticky sm:top-4 sm:block">
            <CartSummary onCheckout={() => router.push(`/requests/new/${restaurantId}/checkout`)} />
          </div>

          {cart.itemCount > 0 && (
            <button
              className="fixed inset-x-0 bottom-0 z-40 flex items-center justify-between bg-primary px-4 py-3 text-sm font-medium text-primary-foreground sm:hidden"
              onClick={() => router.push(`/requests/new/${restaurantId}/checkout`)}
            >
              <span>
                {cart.itemCount} item{cart.itemCount === 1 ? "" : "s"}
              </span>
              <span>{formatCents(cart.totalCents)} · Review order</span>
            </button>
          )}

          {activeItem && (
            <ItemCustomizeDialog
              item={activeItem}
              onClose={() => setActiveItem(null)}
              onAdd={({ selections, quantity, specialInstructions }) => {
                const selectedOptions: CartSelectedOption[] = [];
                for (const group of activeItem.customization_groups) {
                  for (const optionId of selections[group.id] ?? []) {
                    const option = group.options.find((o) => o.id === optionId)!;
                    selectedOptions.push({
                      groupId: group.id,
                      optionId: option.id,
                      name: option.name,
                      priceDeltaCents: option.price_delta_cents,
                    });
                  }
                }
                cart.addLine({
                  menuItemId: activeItem.id,
                  name: activeItem.name,
                  basePriceCents: activeItem.price_cents,
                  quantity,
                  selectedOptions,
                  specialInstructions,
                });
                setActiveItem(null);
              }}
            />
          )}
        </div>
      )}
    </RequireAuth>
  );
}

function CartSummary({ onCheckout }: { onCheckout: () => void }) {
  const cart = useCart();
  if (cart.lines.length === 0) {
    return <p className="text-sm text-muted-foreground">Your cart is empty.</p>;
  }
  return (
    <Card>
      <CardHeader>
        <CardTitle>Your order</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="flex flex-col gap-2">
          {cart.lines.map((line, i) => (
            <div key={i} className="text-sm">
              <div className="flex items-center justify-between gap-2">
                <span>
                  {line.quantity}x {line.name}
                </span>
                <button className="text-xs text-muted-foreground hover:text-destructive" onClick={() => cart.removeLine(i)}>
                  Remove
                </button>
              </div>
              {line.selectedOptions.map((o) => (
                <p key={o.optionId} className="text-xs text-muted-foreground">
                  + {o.name}
                </p>
              ))}
            </div>
          ))}
        </div>
        <div className="mt-3 flex items-center justify-between border-t border-border pt-3 font-medium text-foreground">
          <span>Total</span>
          <span>{formatCents(cart.totalCents)}</span>
        </div>
        <Button className="mt-3 w-full" onClick={onCheckout}>
          Review order
        </Button>
      </CardContent>
    </Card>
  );
}
