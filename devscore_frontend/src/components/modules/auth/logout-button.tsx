"use client";

import { useQueryClient } from "@tanstack/react-query";
import { LogOut } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/apiClient";

export function LogoutButton() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [pending, setPending] = useState(false);

  async function handleLogout() {
    setPending(true);
    try {
      await apiClient("/auth/logout", { method: "POST" });
    } catch {
      // Clear the local session even if the API call failed.
    } finally {
      queryClient.clear();
      setPending(false);
      router.push("/login");
      router.refresh();
    }
  }

  return (
    <Button
      type="button"
      variant="ghost"
      size="sm"
      onClick={handleLogout}
      disabled={pending}
    >
      <LogOut className="size-4" aria-hidden="true" />
      {pending ? "Logging out..." : "Log out"}
    </Button>
  );
}
