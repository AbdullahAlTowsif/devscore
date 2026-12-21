import type { Metadata } from "next";
import { KeyRound } from "lucide-react";
import Link from "next/link";
import { redirect } from "next/navigation";

import { CompanyProfileForm } from "@/components/modules/profile/company-profile-form";
import { DemoReadonlyBanner } from "@/components/modules/profile/demo-readonly-banner";
import { StatusBadge } from "@/components/shared/status-badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ApiError, serverFetch } from "@/lib/serverFetch";
import type { User } from "@/types/auth";
import type { CompanyProfile } from "@/types/profile";

export const metadata: Metadata = {
  title: "Company Profile",
  description: "Manage your DevScore company profile, logo and account standing.",
};

export default async function RecruiterProfilePage() {
  let user: User;
  let company: CompanyProfile;
  try {
    [user, company] = await Promise.all([
      serverFetch<User>("/users/me"),
      serverFetch<CompanyProfile>("/companies/me"),
    ]);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      redirect("/login?next=/recruiter/profile");
    }
    throw error;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Profile</h1>
        <p className="text-muted-foreground">
          Keep your company profile and logo up to date for candidates.
        </p>
      </div>

      {user.is_demo ? (
        <DemoReadonlyBanner message="You can explore this company profile, but editing company details and uploading or removing a logo are disabled for demo accounts." />
      ) : null}

      <CompanyProfileForm initialCompany={company} disabled={user.is_demo} />

      <Card>
        <CardHeader>
          <CardTitle>Credits &amp; status</CardTitle>
          <CardDescription>
            Your credit balance and account status are managed by DevScore and
            cannot be edited here.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-start gap-8">
          <div className="space-y-1">
            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Credit balance
            </p>
            <p className="text-2xl font-semibold tracking-tight">
              {company.credit_balance}
            </p>
            <p className="max-w-xs text-xs text-muted-foreground">
              Credits available for assessments and candidate invitations.
            </p>
          </div>
          <div className="space-y-1">
            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Account status
            </p>
            <StatusBadge
              status={company.status}
              label={company.status === "active" ? "Active" : "Suspended"}
            />
            <p className="max-w-xs text-xs text-muted-foreground">
              Contact support if you believe your account status is incorrect.
            </p>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Account security</CardTitle>
          <CardDescription>
            Change your password and review how you sign in to DevScore.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button asChild variant="outline">
            <Link href="/account/security">
              <KeyRound className="size-4" aria-hidden="true" />
              Account security
            </Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
