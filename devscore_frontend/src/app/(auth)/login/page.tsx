import type { Metadata } from "next";

import { LoginForm } from "@/components/modules/auth/login-form";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export const metadata: Metadata = {
  title: "Login",
  description: "Log in to your DevScore account or use one-click demo login.",
};

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const nextPath = typeof params.next === "string" ? params.next : undefined;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Welcome Back</CardTitle>
        <CardDescription>
          Log in to continue to your DevScore workspace.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <LoginForm
          nextPath={nextPath}
          verified={params.verified === "1"}
          resetComplete={params.reset === "1"}
        />
      </CardContent>
    </Card>
  );
}
