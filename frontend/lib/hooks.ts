import { useQuery } from "@tanstack/react-query";
import { api, ApiError } from "./api";
import type { Balances, User } from "./types";

export function useCurrentUser() {
  return useQuery<{ user: User }, ApiError>({
    queryKey: ["me"],
    queryFn: () => api.get("/auth/me"),
    retry: false,
  });
}

export function useBalances(enabled: boolean) {
  return useQuery<Balances, ApiError>({
    queryKey: ["balances"],
    queryFn: () => api.get("/me/balances"),
    enabled,
    retry: false,
  });
}

export function formatCents(cents: number): string {
  return `$${(cents / 100).toFixed(2)}`;
}
