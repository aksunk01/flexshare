"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";
import { formatCents } from "@/lib/hooks";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import type { MealRequest } from "@/lib/types";

export default function RequestsPage() {
  const { data, isLoading } = useQuery<MealRequest[]>({
    queryKey: ["requests"],
    queryFn: () => api.get("/requests?status=open"),
  });

  return (
    <RequireAuth>
      {() => (
        <div className="flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <h1 className="text-lg font-semibold">Open requests</h1>
            <Link href="/requests/new">
              <Button size="sm">New request</Button>
            </Link>
          </div>
          {isLoading && <p className="text-sm text-muted-foreground">Loading...</p>}
          {!isLoading && !data?.length && <p className="text-sm text-muted-foreground">No open requests.</p>}
          <div className="flex flex-col gap-2">
            {data?.map((r) => (
              <Link key={r.id} href={`/requests/${r.id}`}>
                <Card className="hover:bg-muted">
                  <CardHeader>
                    <CardTitle>{r.title}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <p>{r.description}</p>
                    <p className="mt-1 font-medium text-foreground">Up to {formatCents(r.max_price_cents)}</p>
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
