"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { RequireAuth } from "@/components/require-auth";
import { useBalances, formatCents } from "@/lib/hooks";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { Transaction } from "@/lib/types";

function BalancesCard() {
  const { data, isLoading, error } = useBalances(true);

  if (isLoading) return <p className="text-sm text-muted-foreground">Loading balances...</p>;
  if (error) return <p className="text-sm text-destructive">Could not load balances: {error.message}</p>;
  if (!data) return null;

  return (
    <Card>
      <CardHeader>
        <CardTitle>My dining balances</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-3 gap-4 text-foreground">
          <div>
            <div className="text-xs text-muted-foreground">Flex Points</div>
            <div className="text-xl font-semibold">{formatCents(data.flex_points_cents)}</div>
          </div>
          <div>
            <div className="text-xs text-muted-foreground">Meal Swipes</div>
            <div className="text-xl font-semibold">{data.meal_swipes === null ? "Unlimited" : data.meal_swipes}</div>
          </div>
          <div>
            <div className="text-xs text-muted-foreground">Cardinal Cash</div>
            <div className="text-xl font-semibold">{formatCents(data.cardinal_cash_cents)}</div>
          </div>
        </div>
        {data.is_stale && <p className="mt-2 text-xs text-amber-700">Balance data may be out of date.</p>}
        <p className="mt-2 text-xs text-muted-foreground">Source: {data.source}</p>
      </CardContent>
    </Card>
  );
}

function MyTransactions() {
  const { data, isLoading } = useQuery<Transaction[]>({
    queryKey: ["transactions", "mine"],
    queryFn: () => api.get("/transactions"),
  });

  if (isLoading) return <p className="text-sm text-muted-foreground">Loading transactions...</p>;
  if (!data?.length) return <p className="text-sm text-muted-foreground">No transactions yet.</p>;

  return (
    <div className="flex flex-col gap-2">
      {data.map((t) => (
        <Link key={t.id} href={`/transactions/${t.id}`}>
          <Card className="hover:bg-muted">
            <CardContent className="flex items-center justify-between">
              <span>{formatCents(t.amount_cents)}</span>
              <Badge>{t.status}</Badge>
            </CardContent>
          </Card>
        </Link>
      ))}
    </div>
  );
}

export default function DashboardPage() {
  return (
    <RequireAuth>
      {(user) => (
        <div className="flex flex-col gap-6">
          <h1 className="text-lg font-semibold">Welcome, {user.full_name}</h1>
          <BalancesCard />
          <div>
            <h2 className="mb-2 font-medium">My transactions</h2>
            <MyTransactions />
          </div>
        </div>
      )}
    </RequireAuth>
  );
}
