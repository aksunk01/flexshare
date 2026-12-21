"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useParams, useRouter } from "next/navigation";
import { RequireAuth } from "@/components/require-auth";
import { api, ApiError } from "@/lib/api";
import { useCart } from "@/lib/cart-context";
import { formatCents } from "@/lib/hooks";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";

export default function CheckoutPage() {
  const { restaurantId } = useParams<{ restaurantId: string }>();
  const router = useRouter();
  const cart = useCart();
  const [buyerOffer, setBuyerOffer] = useState("");
  const [pickupTime, setPickupTime] = useState("");
  const [expiresAt, setExpiresAt] = useState("");
  const [instructions, setInstructions] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [priceChangeTotalCents, setPriceChangeTotalCents] = useState<number | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (cart.lines.length === 0) router.replace("/requests/new");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (cart.lines.length === 0) return null;

  const estimatedTotalCents = cart.totalCents;
  const buyerOfferCents = Math.round((parseFloat(buyerOffer) || 0) * 100);
  const savingsCents = estimatedTotalCents - buyerOfferCents;
  const savingsPct = estimatedTotalCents > 0 ? (savingsCents / estimatedTotalCents) * 100 : 0;

  async function submit(clientTotalCents: number) {
    setError(null);
    setSubmitting(true);
    try {
      const request = await api.post<{ id: string }>("/requests/from-cart", {
        restaurant_id: restaurantId,
        items: cart.lines.map((line) => ({
          menu_item_id: line.menuItemId,
          quantity: line.quantity,
          selected_option_ids: line.selectedOptions.map((o) => o.optionId),
          special_instructions: line.specialInstructions,
        })),
        buyer_offer_cents: buyerOfferCents,
        client_total_cents: clientTotalCents,
        pickup_time: pickupTime ? new Date(pickupTime).toISOString() : null,
        instructions,
        expires_at: expiresAt ? new Date(expiresAt).toISOString() : null,
      });
      cart.clearCart();
      router.push(`/requests/${request.id}`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        try {
          const parsed = JSON.parse(err.message) as { new_total_cents: number };
          setPriceChangeTotalCents(parsed.new_total_cents);
        } catch {
          setError(err.message);
        }
      } else {
        setError(err instanceof ApiError ? err.message : "Could not create request");
      }
    } finally {
      setSubmitting(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    submit(estimatedTotalCents);
  }

  return (
    <RequireAuth>
      {() => (
        <div className="mx-auto flex max-w-sm flex-col gap-4">
          <h1 className="text-lg font-semibold">Review your order</h1>

          <Card>
            <CardHeader>
              <CardTitle>{cart.restaurantName}</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="flex flex-col gap-2">
                {cart.lines.map((line, i) => (
                  <div key={i} className="text-sm">
                    <div className="flex justify-between">
                      <span>
                        {line.quantity}x {line.name}
                      </span>
                      <span>{formatCents((line.basePriceCents + line.selectedOptions.reduce((s, o) => s + o.priceDeltaCents, 0)) * line.quantity)}</span>
                    </div>
                    {line.selectedOptions.map((o) => (
                      <p key={o.optionId} className="text-xs text-muted-foreground">
                        + {o.name}
                      </p>
                    ))}
                    {line.specialInstructions && (
                      <p className="text-xs text-muted-foreground">Note: {line.specialInstructions}</p>
                    )}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          <form onSubmit={onSubmit} className="flex flex-col gap-3">
            <div>
              <Label htmlFor="buyer_offer">Amount you'll pay the seller ($)</Label>
              <Input
                id="buyer_offer"
                type="number"
                step="0.01"
                min="0.01"
                value={buyerOffer}
                onChange={(e) => setBuyerOffer(e.target.value)}
                required
              />
            </div>
            <div>
              <Label htmlFor="pickup_time">Desired pickup time (optional)</Label>
              <Input id="pickup_time" type="datetime-local" value={pickupTime} onChange={(e) => setPickupTime(e.target.value)} />
            </div>
            <div>
              <Label htmlFor="expires_at">Request expires at (optional)</Label>
              <Input id="expires_at" type="datetime-local" value={expiresAt} onChange={(e) => setExpiresAt(e.target.value)} />
            </div>
            <div>
              <Label htmlFor="instructions">Additional instructions (optional)</Label>
              <Textarea id="instructions" value={instructions} onChange={(e) => setInstructions(e.target.value)} />
            </div>

            <Card>
              <CardContent className="flex flex-col gap-1 py-3 text-sm">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Estimated meal cost</span>
                  <span>{formatCents(estimatedTotalCents)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Your offer</span>
                  <span>{buyerOffer ? formatCents(buyerOfferCents) : "-"}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Your savings</span>
                  <span>
                    {buyerOffer ? `${formatCents(savingsCents)} (${savingsPct.toFixed(0)}%)` : "-"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Seller receives</span>
                  <span>{buyerOffer ? formatCents(buyerOfferCents) : "-"}</span>
                </div>
                <div className="flex justify-between border-t border-border pt-1 font-medium text-foreground">
                  <span>Est. Flex Points the seller will need</span>
                  <span>{formatCents(estimatedTotalCents)}</span>
                </div>
              </CardContent>
            </Card>

            {error && <p className="text-sm text-destructive">{error}</p>}
            <Button type="submit" disabled={submitting}>
              {submitting ? "Submitting..." : "Publish request"}
            </Button>
          </form>

          <Dialog
            open={priceChangeTotalCents !== null}
            onClose={() => setPriceChangeTotalCents(null)}
            title="Menu price changed"
          >
            <p className="text-sm text-muted-foreground">
              The menu changed since you built this cart. The new estimated total is{" "}
              {priceChangeTotalCents !== null && formatCents(priceChangeTotalCents)}. Submit with this total?
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button className="text-sm text-muted-foreground hover:text-foreground" onClick={() => setPriceChangeTotalCents(null)}>
                Cancel
              </button>
              <Button
                size="sm"
                onClick={() => {
                  const total = priceChangeTotalCents!;
                  setPriceChangeTotalCents(null);
                  submit(total);
                }}
              >
                Confirm and submit
              </Button>
            </div>
          </Dialog>
        </div>
      )}
    </RequireAuth>
  );
}
