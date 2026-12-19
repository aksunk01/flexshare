"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";
import { formatCents } from "@/lib/hooks";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import type { Listing } from "@/lib/types";

export default function ListingsPage() {
  const { data, isLoading } = useQuery<Listing[]>({
    queryKey: ["listings"],
    queryFn: () => api.get("/listings?status=active"),
  });

  return (
    <RequireAuth>
      {() => (
        <div className="flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <h1 className="text-lg font-semibold">Active listings</h1>
            <Link href="/listings/new">
              <Button size="sm">New listing</Button>
            </Link>
          </div>
          {isLoading && <p className="text-sm text-muted-foreground">Loading...</p>}
          {!isLoading && !data?.length && <p className="text-sm text-muted-foreground">No active listings.</p>}
          <div className="flex flex-col gap-2">
            {data?.map((l) => (
              <Link key={l.id} href={`/listings/${l.id}`}>
                <Card className="hover:bg-muted">
                  <CardHeader>
                    <CardTitle>{l.title}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <p>{l.description}</p>
                    <p className="mt-1 font-medium text-foreground">{formatCents(l.price_cents)}</p>
                  </CardContent>
                </Card>
              </Link>
            ))}
          </div>
        </div>
      )}
    </RequireAuth>
  );
}
