import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { AppShell } from "@/components/shared/app-shell";
import { ApiError, serverFetch } from "@/lib/serverFetch";
import type { User } from "@/types/auth";

export default async function ProtectedLayout({
  children,
}: {
  children: ReactNode;
}) {
  let user: User;
  try {
    user = await serverFetch<User>("/users/me");
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      redirect("/login");
    }
    throw error;
  }

  return <AppShell user={user}>{children}</AppShell>;
}
