"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useCurrentUser } from "@/lib/hooks";

export default function Home() {
  const router = useRouter();
  const { data, isLoading, isError } = useCurrentUser();

  useEffect(() => {
    if (isLoading) return;
    router.replace(data?.user ? "/dashboard" : "/login");
  }, [isLoading, data, isError, router]);

  return null;
}
