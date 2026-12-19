"use client";

import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { formatCents } from "@/lib/hooks";
import type { DevAccount } from "@/lib/types";

/** Dev-only account switcher + "DEMO MODE" banner. Only rendered when
 * NEXT_PUBLIC_APP_ENV=development; the backend also 404s these routes
 * outside development, so this is never reachable in production either way.
 */
export function DevSwitcher() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { data: accounts } = useQuery<DevAccount[]>({
    queryKey: ["dev-accounts"],
    queryFn: () => api.get("/dev/accounts"),
  });

  if (process.env.NEXT_PUBLIC_APP_ENV !== "development") return null;

  async function switchTo(userId: string) {
    await api.post(`/dev/switch/${userId}`);
    // Switching accounts must never leak the previous user's cached data.
    queryClient.clear();
    router.push("/dashboard");
    router.refresh();
  }

  return (
    <div className="flex items-center gap-2 bg-amber-100 px-3 py-1.5 text-xs text-amber-900">
      <span className="font-semibold uppercase tracking-wide">Demo mode</span>
      <select
        className="rounded border border-amber-300 bg-white px-2 py-1 text-xs"
        defaultValue=""
        onChange={(e) => e.target.value && switchTo(e.target.value)}
      >
        <option value="" disabled>
          Switch test account...
        </option>
        {accounts?.map((a) => (
          <option key={a.id} value={a.id}>
            {a.full_name} ({formatCents(a.flex_points_cents)} Flex)
          </option>
        ))}
      </select>
    </div>
  );
}
