import type { Metadata } from "next";

import { VerifyEmailPanel } from "@/components/modules/auth/verify-email-panel";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export const metadata: Metadata = {
  title: "Verify Email",
  description: "Verify your DevScore email address.",
  robots: { index: false, follow: false },
};

export default async function VerifyEmailPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const token = typeof params.token === "string" ? params.token : undefined;
  const email = typeof params.email === "string" ? params.email : undefined;
  const sent = params.sent === "1";

  return (
    <Card>
      <CardHeader>
        <CardTitle>Email Verification</CardTitle>
        <CardDescription>
          Confirm your email address to activate your DevScore account.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <VerifyEmailPanel token={token} email={email} sent={sent} />
      </CardContent>
    </Card>
  );
}
