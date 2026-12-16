import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { AppShell } from "@/components/shared/app-shell";
import { ApiError, serverFetch } from "@/lib/serverFetch";
import { ROLE_HOME, type User } from "@/types/auth";

export default async function AdminLayout({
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

  if (user.role !== "admin") {
    redirect(ROLE_HOME[user.role]);
  }

  return <AppShell user={user}>{children}</AppShell>;
}
