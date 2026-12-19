"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useCurrentUser } from "@/lib/hooks";
import { Button } from "@/components/ui/button";

export function Nav() {
  const { data } = useCurrentUser();
  const router = useRouter();
  const queryClient = useQueryClient();

  if (!data?.user) return null;

  async function logout() {
    await api.post("/auth/logout");
    queryClient.clear();
    router.push("/login");
  }

  return (
    <nav className="flex items-center justify-between border-b border-border px-4 py-3">
      <div className="flex items-center gap-4 text-sm font-medium">
        <Link href="/dashboard">FlexShare</Link>
        <Link href="/listings" className="text-muted-foreground hover:text-foreground">
          Listings
        </Link>
        <Link href="/requests" className="text-muted-foreground hover:text-foreground">
          Requests
        </Link>
        <Link href="/notifications" className="text-muted-foreground hover:text-foreground">
          Notifications
        </Link>
        {data.user.is_admin && (
          <Link href="/dev/balances" className="text-muted-foreground hover:text-foreground">
            Dev balances
          </Link>
        )}
      </div>
      <div className="flex items-center gap-3 text-sm">
        <span className="text-muted-foreground">{data.user.full_name}</span>
        <Button variant="outline" size="sm" onClick={logout}>
          Log out
        </Button>
      </div>
    </nav>
  );
}
