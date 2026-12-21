"use client";

import { useParams, useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api, ApiError } from "@/lib/api";
import { formatCents } from "@/lib/hooks";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { MealRequest, User } from "@/lib/types";

export default function RequestDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [amount, setAmount] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const { data: request, isLoading } = useQuery<MealRequest>({
    queryKey: ["requests", id],
    queryFn: () => api.get(`/requests/${id}`),
  });

  async function accept() {
    setError(null);
    setSubmitting(true);
    try {
      const amountCents = amount ? Math.round(parseFloat(amount) * 100) : undefined;
      const txn = await api.post<{ id: string }>(`/transactions/from-request/${id}`, {
        amount_cents: amountCents,
      });
      queryClient.invalidateQueries({ queryKey: ["transactions", "mine"] });
      router.push(`/transactions/${txn.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not accept request");
    } finally {
      setSubmitting(false);
    }
  }

  async function cancel() {
    setSubmitting(true);
    try {
      await api.post(`/requests/${id}/cancel`);
      queryClient.invalidateQueries({ queryKey: ["requests"] });
      router.push("/requests");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not cancel request");
    } finally {
      setSubmitting(false);
    }
  }

  if (isLoading || !request) return <p className="text-sm text-muted-foreground">Loading...</p>;

  return (
    <RequireAuth>
      {(user: User) => {
        const isOwner = user.id === request.requester_id;
        return (
          <div className="mx-auto max-w-sm">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center justify-between">
                  {request.title} <Badge>{request.status}</Badge>
                </CardTitle>
              </CardHeader>
              <CardContent>
                {request.restaurant_id ? (
                  <div>
                    <p className="text-sm text-muted-foreground">From {request.restaurant_name}</p>
                    <div className="mt-2 flex flex-col gap-2">
                      {request.items?.map((item) => (
                        <div key={item.id} className="text-sm">
                          <div className="flex justify-between">
                            <span>
                              {item.quantity}x {item.item_name}
                            </span>
                            <span>{formatCents(item.line_total_cents)}</span>
                          </div>
                          {item.customizations.map((c, i) => (
                            <p key={i} className="text-xs text-muted-foreground">
                              + {c.option_name}
                            </p>
                          ))}
                          {item.special_instructions && (
                            <p className="text-xs text-muted-foreground">Note: {item.special_instructions}</p>
                          )}
                        </div>
                      ))}
                    </div>
                    {request.estimated_total_cents !== null && (
                      <p className="mt-2 text-xs text-muted-foreground">
                        Estimated meal cost: {formatCents(request.estimated_total_cents)}
                      </p>
                    )}
                    {request.description && <p className="mt-2 text-sm">{request.description}</p>}
                    {request.pickup_time && (
                      <p className="mt-1 text-xs text-muted-foreground">
                        Pickup: {new Date(request.pickup_time).toLocaleString()}
                      </p>
                    )}
                  </div>
                ) : (
                  <p>{request.description}</p>
                )}
                <p className="mt-2 font-medium text-foreground">Up to {formatCents(request.max_price_cents)}</p>
                {error && <p className="mt-2 text-sm text-destructive">{error}</p>}
                {!isOwner && request.status === "open" && (
                  <div className="mt-4 flex flex-col gap-2">
                    <div>
                      <Label htmlFor="amount">Your price ($, optional, up to max)</Label>
                      <Input
                        id="amount"
                        type="number"
                        step="0.01"
                        placeholder={(request.max_price_cents / 100).toFixed(2)}
                        value={amount}
                        onChange={(e) => setAmount(e.target.value)}
                      />
                    </div>
                    <Button onClick={accept} disabled={submitting}>
                      Fulfil this request
                    </Button>
                  </div>
                )}
                {isOwner && request.status === "open" && (
                  <Button className="mt-4" variant="outline" onClick={cancel} disabled={submitting}>
                    Cancel request
                  </Button>
                )}
              </CardContent>
            </Card>
          </div>
        );
      }}
    </RequireAuth>
  );
}
