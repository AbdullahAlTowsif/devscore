import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { ChangePasswordForm } from "@/components/modules/auth/change-password-form";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ApiError, serverFetch } from "@/lib/serverFetch";
import type { User } from "@/types/auth";

export const metadata: Metadata = {
  title: "Account Security",
  description: "Manage your DevScore password and account security.",
};

export default async function AccountSecurityPage() {
  let user: User;
  try {
    user = await serverFetch<User>("/users/me");
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      redirect("/login?next=/account/security");
    }
    throw error;
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Account security
        </h1>
        <p className="text-muted-foreground">
          Manage how you sign in and keep your DevScore account secure.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Change password</CardTitle>
          <CardDescription>
            Choose a strong password of at least 8 characters. Changing your
            password signs out all other sessions; this browser stays logged in.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <ChangePasswordForm user={user} />
        </CardContent>
      </Card>
    </div>
  );
}
