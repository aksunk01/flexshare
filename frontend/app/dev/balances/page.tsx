"use client";

import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { RequireAuth } from "@/components/require-auth";
import { api, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { DevAccount } from "@/lib/types";

function AccountRow({ account }: { account: DevAccount }) {
  const queryClient = useQueryClient();
  const [flex, setFlex] = useState((account.flex_points_cents / 100).toFixed(2));
  const [swipes, setSwipes] = useState(account.meal_swipes === null ? "" : String(account.meal_swipes));
  const [unlimited, setUnlimited] = useState(account.meal_swipes === null);
  const [cash, setCash] = useState((account.cardinal_cash_cents / 100).toFixed(2));
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function save() {
    setError(null);
    setSaving(true);
    try {
      await api.post(`/dev/balances/${account.id}`, {
        flex_points_cents: Math.round(parseFloat(flex) * 100),
        unlimited_meal_swipes: unlimited,
        meal_swipes: unlimited ? null : parseInt(swipes || "0", 10),
        cardinal_cash_cents: Math.round(parseFloat(cash) * 100),
      });
      queryClient.invalidateQueries({ queryKey: ["dev-accounts"] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  async function toggleFlag(flag: "simulate_unavailable" | "simulate_stale" | "simulate_insufficient_funds") {
    setSaving(true);
    try {
      await api.post(`/dev/balances/${account.id}`, { [flag]: !account[flag] });
      queryClient.invalidateQueries({ queryKey: ["dev-accounts"] });
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          {account.full_name} <span className="text-xs text-muted-foreground">{account.email}</span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-3 gap-2">
          <label className="text-xs">
            Flex Points ($)
            <Input value={flex} onChange={(e) => setFlex(e.target.value)} />
          </label>
          <label className="text-xs">
            Meal swipes
            <Input value={swipes} disabled={unlimited} onChange={(e) => setSwipes(e.target.value)} />
          </label>
          <label className="text-xs">
            Cardinal Cash ($)
            <Input value={cash} onChange={(e) => setCash(e.target.value)} />
          </label>
        </div>
        <label className="mt-2 flex items-center gap-2 text-xs">
          <input type="checkbox" checked={unlimited} onChange={(e) => setUnlimited(e.target.checked)} />
          Unlimited meal swipes
        </label>
        <div className="mt-2 flex flex-wrap gap-2 text-xs">
          <Button size="sm" variant={account.simulate_unavailable ? "destructive" : "outline"} onClick={() => toggleFlag("simulate_unavailable")} disabled={saving}>
            Simulate unavailable: {account.simulate_unavailable ? "on" : "off"}
          </Button>
          <Button size="sm" variant={account.simulate_stale ? "destructive" : "outline"} onClick={() => toggleFlag("simulate_stale")} disabled={saving}>
            Simulate stale: {account.simulate_stale ? "on" : "off"}
          </Button>
          <Button size="sm" variant={account.simulate_insufficient_funds ? "destructive" : "outline"} onClick={() => toggleFlag("simulate_insufficient_funds")} disabled={saving}>
            Simulate insufficient funds: {account.simulate_insufficient_funds ? "on" : "off"}
          </Button>
        </div>
        {error && <p className="mt-2 text-sm text-destructive">{error}</p>}
        <Button className="mt-3" size="sm" onClick={save} disabled={saving}>
          Save
        </Button>
      </CardContent>
    </Card>
  );
}

function ResetControl() {
  const queryClient = useQueryClient();
  const [confirm, setConfirm] = useState("");
  const [status, setStatus] = useState<string | null>(null);
  const [resetting, setResetting] = useState(false);

  async function reset() {
    setResetting(true);
    setStatus(null);
    try {
      await api.post("/dev/reset", { confirm });
      setStatus("Database reset to initial seeded state.");
      queryClient.clear();
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Reset failed");
    } finally {
      setResetting(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Reset database</CardTitle>
      </CardHeader>
      <CardContent>
        <p>Type RESET to confirm. This wipes all data and reseeds the 8 test accounts and demo marketplace data.</p>
        <div className="mt-2 flex gap-2">
          <Input value={confirm} onChange={(e) => setConfirm(e.target.value)} placeholder="RESET" />
          <Button variant="destructive" disabled={confirm !== "RESET" || resetting} onClick={reset}>
            Reset
          </Button>
        </div>
        {status && <p className="mt-2">{status}</p>}
      </CardContent>
    </Card>
  );
}

export default function DevBalancesPage() {
  const { data: accounts, isLoading } = useQuery<DevAccount[]>({
    queryKey: ["dev-accounts"],
    queryFn: () => api.get("/dev/accounts"),
  });

  if (process.env.NEXT_PUBLIC_APP_ENV !== "development") {
    return <p className="text-sm text-destructive">Dev tools are not available outside development.</p>;
  }

  return (
    <RequireAuth>
      {(user) =>
        !user.is_admin ? (
          <p className="text-sm text-destructive">Admin access required.</p>
        ) : (
          <div className="flex flex-col gap-4">
            <h1 className="text-lg font-semibold">Dev balance controls</h1>
            <p className="text-xs text-muted-foreground">
              Balances shown here are simulated (mock provider), not real dining accounts.
            </p>
            {isLoading && <p className="text-sm text-muted-foreground">Loading...</p>}
            {accounts?.map((a) => (
              <AccountRow key={a.id} account={a} />
            ))}
            <ResetControl />
          </div>
        )
      }
    </RequireAuth>
  );
}
