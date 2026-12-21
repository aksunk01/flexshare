"use client";

import { useParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api, ApiError } from "@/lib/api";
import { formatCents } from "@/lib/hooks";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { Transaction, TransactionMessage, User } from "@/lib/types";

function Messages({ transactionId, me }: { transactionId: string; me: string }) {
  const queryClient = useQueryClient();
  const [body, setBody] = useState("");
  const [sending, setSending] = useState(false);

  const { data: messages } = useQuery<TransactionMessage[]>({
    queryKey: ["transactions", transactionId, "messages"],
    queryFn: () => api.get(`/transactions/${transactionId}/messages`),
    refetchInterval: 5000,
  });

  async function send(e: FormEvent) {
    e.preventDefault();
    if (!body.trim()) return;
    setSending(true);
    try {
      await api.post(`/transactions/${transactionId}/messages`, { body });
      setBody("");
      queryClient.invalidateQueries({ queryKey: ["transactions", transactionId, "messages"] });
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="mt-4">
      <h3 className="mb-2 font-medium">Messages</h3>
      <div className="mb-2 flex max-h-56 flex-col gap-1 overflow-y-auto">
        {messages?.map((m) => (
          <div key={m.id} className={`rounded px-2 py-1 text-sm ${m.sender_id === me ? "self-end bg-primary text-primary-foreground" : "self-start bg-muted"}`}>
            {m.body}
          </div>
        ))}
        {!messages?.length && <p className="text-sm text-muted-foreground">No messages yet.</p>}
      </div>
      <form onSubmit={send} className="flex gap-2">
        <Input value={body} onChange={(e) => setBody(e.target.value)} placeholder="Message..." />
        <Button type="submit" disabled={sending}>
          Send
        </Button>
      </form>
    </div>
  );
}

export default function TransactionDetailPage() {
  const { id } = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [reviewRating, setReviewRating] = useState("5");
  const [reviewBody, setReviewBody] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { data: txn, isLoading } = useQuery<Transaction>({
    queryKey: ["transactions", id],
    queryFn: () => api.get(`/transactions/${id}`),
    refetchInterval: 5000,
  });

  async function act(action: "mark-placed" | "complete" | "cancel") {
    setError(null);
    setSubmitting(true);
    try {
      await api.post(`/transactions/${id}/${action}`);
      queryClient.invalidateQueries({ queryKey: ["transactions", id] });
      queryClient.invalidateQueries({ queryKey: ["balances"] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Action failed");
    } finally {
      setSubmitting(false);
    }
  }

  async function submitReview(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await api.post(`/reviews/transactions/${id}`, { rating: Number(reviewRating), body: reviewBody });
      setReviewBody("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit review");
    } finally {
      setSubmitting(false);
    }
  }

  if (isLoading || !txn) return <p className="text-sm text-muted-foreground">Loading...</p>;

  return (
    <RequireAuth>
      {(user: User) => {
        const isBuyer = user.id === txn.buyer_id;
        const isSeller = user.id === txn.seller_id;
        return (
          <div className="mx-auto max-w-sm">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center justify-between">
                  Transaction <Badge>{txn.status}</Badge>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="font-medium text-foreground">{formatCents(txn.amount_cents)}</p>
                <p className="text-xs">You are the {isBuyer ? "buyer" : "seller"}.</p>

                {txn.request_items && txn.request_items.length > 0 && (
                  <div className="mt-3 border-t border-border pt-3">
                    <h3 className="mb-2 font-medium">Order summary</h3>
                    <p className="mb-1 text-xs text-muted-foreground">
                      Reference this while placing the actual order on Grubhub.
                    </p>
                    <div className="flex flex-col gap-2">
                      {txn.request_items.map((item) => (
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
                  </div>
                )}

                {error && <p className="mt-2 text-sm text-destructive">{error}</p>}
                <div className="mt-4 flex flex-wrap gap-2">
                  {isSeller && txn.status === "accepted" && (
                    <Button disabled={submitting} onClick={() => act("mark-placed")}>
                      Mark order placed
                    </Button>
                  )}
                  {isBuyer && txn.status === "placed" && (
                    <Button disabled={submitting} onClick={() => act("complete")}>
                      Confirm received
                    </Button>
                  )}
                  {txn.status === "accepted" && (
                    <Button variant="outline" disabled={submitting} onClick={() => act("cancel")}>
                      Cancel
                    </Button>
                  )}
                </div>

                {txn.status === "completed" && (
                  <form onSubmit={submitReview} className="mt-4 flex flex-col gap-2 border-t border-border pt-4">
                    <h3 className="font-medium">Leave a review</h3>
                    <select
                      className="h-9 rounded-md border border-border px-2 text-sm"
                      value={reviewRating}
                      onChange={(e) => setReviewRating(e.target.value)}
                    >
                      {[5, 4, 3, 2, 1].map((n) => (
                        <option key={n} value={n}>
                          {n} star{n === 1 ? "" : "s"}
                        </option>
                      ))}
                    </select>
                    <Input
                      placeholder="Optional comment"
                      value={reviewBody}
                      onChange={(e) => setReviewBody(e.target.value)}
                    />
                    <Button type="submit" disabled={submitting}>
                      Submit review
                    </Button>
                  </form>
                )}

                <Messages transactionId={txn.id} me={user.id} />
              </CardContent>
            </Card>
          </div>
        );
      }}
    </RequireAuth>
  );
}
