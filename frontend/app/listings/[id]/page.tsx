"use client";

import { useParams, useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api, ApiError } from "@/lib/api";
import { formatCents } from "@/lib/hooks";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { Listing, User } from "@/lib/types";

export default function ListingDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const { data: listing, isLoading } = useQuery<Listing>({
    queryKey: ["listings", id],
    queryFn: () => api.get(`/listings/${id}`),
  });

  async function accept() {
    setError(null);
    setSubmitting(true);
    try {
      const txn = await api.post<{ id: string }>(`/transactions/from-listing/${id}`);
      queryClient.invalidateQueries({ queryKey: ["transactions", "mine"] });
      router.push(`/transactions/${txn.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not accept listing");
    } finally {
      setSubmitting(false);
    }
  }

  async function cancel() {
    setSubmitting(true);
    try {
      await api.post(`/listings/${id}/cancel`);
      queryClient.invalidateQueries({ queryKey: ["listings"] });
      router.push("/listings");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not cancel listing");
    } finally {
      setSubmitting(false);
    }
  }

  if (isLoading || !listing) return <p className="text-sm text-muted-foreground">Loading...</p>;

  return (
    <RequireAuth>
      {(user: User) => {
        const isOwner = user.id === listing.seller_id;
        return (
          <div className="mx-auto max-w-sm">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center justify-between">
                  {listing.title} <Badge>{listing.status}</Badge>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p>{listing.description}</p>
                <p className="mt-2 font-medium text-foreground">{formatCents(listing.price_cents)}</p>
                {error && <p className="mt-2 text-sm text-destructive">{error}</p>}
                <div className="mt-4 flex gap-2">
                  {!isOwner && listing.status === "active" && (
                    <Button onClick={accept} disabled={submitting}>
                      Accept
                    </Button>
                  )}
                  {isOwner && listing.status === "active" && (
                    <Button variant="outline" onClick={cancel} disabled={submitting}>
                      Cancel listing
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>
          </div>
        );
      }}
    </RequireAuth>
  );
}
