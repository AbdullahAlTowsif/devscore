import type { Metadata } from "next";
import { KeyRound } from "lucide-react";
import Link from "next/link";
import { redirect } from "next/navigation";

import { DemoReadonlyBanner } from "@/components/modules/profile/demo-readonly-banner";
import { CandidateProfileForm } from "@/components/modules/profile/candidate-profile-form";
import { PersonalDetailsForm } from "@/components/modules/profile/personal-details-form";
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
import type { CandidateProfile } from "@/types/profile";

export const metadata: Metadata = {
  title: "Candidate Profile",
  description: "Manage your DevScore candidate profile, resume and personal details.",
};

export default async function CandidateProfilePage() {
  let user: User;
  let profile: CandidateProfile;
  try {
    [user, profile] = await Promise.all([
      serverFetch<User>("/users/me"),
      serverFetch<CandidateProfile>("/candidates/me"),
    ]);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      redirect("/login?next=/dashboard/profile");
    }
    throw error;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Profile</h1>
        <p className="text-muted-foreground">
          Keep your profile, resume and personal details up to date so recruiters
          know who you are.
        </p>
      </div>

      {user.is_demo ? (
        <DemoReadonlyBanner message="You can explore this candidate profile, but changing personal details, editing profile fields, and uploading or removing a photo or resume are disabled for demo accounts." />
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Personal details</CardTitle>
          <CardDescription>
            Your name appears in the sidebar and on your account.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <PersonalDetailsForm user={user} />
        </CardContent>
      </Card>

      <CandidateProfileForm initialProfile={profile} disabled={user.is_demo} />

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
