"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useCurrentUser } from "@/lib/hooks";
import type { User } from "@/lib/types";

export function RequireAuth({ children }: { children: (user: User) => ReactNode }) {
  const router = useRouter();
  const { data, isLoading, isError } = useCurrentUser();

  useEffect(() => {
    if (!isLoading && (isError || !data?.user)) router.replace("/login");
  }, [isLoading, isError, data, router]);

  if (isLoading || !data?.user) return <p className="text-sm text-muted-foreground">Loading...</p>;
  return <>{children(data.user)}</>;
}
