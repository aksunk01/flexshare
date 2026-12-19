"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import type { Notification } from "@/lib/types";

function describe(n: Notification): string {
  const txnId = (n.payload as { transaction_id?: string }).transaction_id;
  switch (n.type) {
    case "transaction_accepted":
      return `A transaction was accepted (${txnId ?? ""})`;
    case "transaction_placed":
      return `Your order was marked placed (${txnId ?? ""})`;
    case "transaction_completed":
      return `A transaction was completed (${txnId ?? ""})`;
    case "transaction_cancelled":
      return `A transaction was cancelled (${txnId ?? ""})`;
    case "new_message":
      return `New message on a transaction (${txnId ?? ""})`;
    default:
      return n.type;
  }
}

export default function NotificationsPage() {
  const queryClient = useQueryClient();
  const { data, isLoading } = useQuery<Notification[]>({
    queryKey: ["notifications"],
    queryFn: () => api.get("/notifications"),
  });

  async function markRead(id: string) {
    await api.post(`/notifications/${id}/read`);
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
  }

  return (
    <RequireAuth>
      {() => (
        <div className="flex flex-col gap-3">
          <h1 className="text-lg font-semibold">Notifications</h1>
          {isLoading && <p className="text-sm text-muted-foreground">Loading...</p>}
          {!isLoading && !data?.length && <p className="text-sm text-muted-foreground">No notifications.</p>}
          {data?.map((n) => (
            <Card key={n.id} className={n.read_at ? "opacity-60" : undefined}>
              <CardContent className="flex items-center justify-between">
                <div>
                  <p className="text-foreground">{describe(n)}</p>
                  <p className="text-xs">{new Date(n.created_at).toLocaleString()}</p>
                </div>
                {!n.read_at && (
                  <Button size="sm" variant="outline" onClick={() => markRead(n.id)}>
                    Mark read
                  </Button>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </RequireAuth>
  );
}
