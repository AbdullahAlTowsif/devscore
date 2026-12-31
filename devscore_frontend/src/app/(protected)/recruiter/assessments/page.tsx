import type { Metadata } from "next";
import { Plus } from "lucide-react";
import Link from "next/link";
import { redirect } from "next/navigation";

import { AssessmentsList } from "@/components/modules/assessments/assessments-list";
import { DemoReadonlyBanner } from "@/components/modules/profile/demo-readonly-banner";
import { Button } from "@/components/ui/button";
import {
  buildAssessmentListPath,
  parseAssessmentListFilters,
} from "@/lib/assessment-query";
import { ApiError, serverFetch } from "@/lib/serverFetch";
import type { PaginatedData } from "@/types/api";
import type { AssessmentListItem } from "@/types/assessment";
import type { User } from "@/types/auth";

export const metadata: Metadata = {
  title: "Assessments",
  description:
    "Create, organize and manage timed assessments built from your problem bank.",
};

type AssessmentsSearchParams = Record<string, string | string[] | undefined>;

export default async function RecruiterAssessmentsPage({
  searchParams,
}: {
  searchParams: Promise<AssessmentsSearchParams>;
}) {
  const resolvedSearchParams = await searchParams;
  const filters = parseAssessmentListFilters(resolvedSearchParams);
  const queryPath = buildAssessmentListPath(filters);

  let data: PaginatedData<AssessmentListItem>;
  let user: User;
  try {
    [data, user] = await Promise.all([
      serverFetch<PaginatedData<AssessmentListItem>>(queryPath),
      serverFetch<User>("/users/me"),
    ]);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      redirect(`/login?next=${encodeURIComponent("/recruiter/assessments")}`);
    }
    throw error;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Assessments</h1>
          <p className="text-muted-foreground">
            Combine problems from your bank into timed assessments and publish
            them to candidates.
          </p>
        </div>
        {user.is_demo ? (
          <Button
            type="button"
            disabled
            title="Demo accounts are read-only"
          >
            <Plus className="size-4" aria-hidden="true" />
            New assessment
          </Button>
        ) : (
          <Button asChild>
            <Link href="/recruiter/assessments/new">
              <Plus className="size-4" aria-hidden="true" />
              New assessment
            </Link>
          </Button>
        )}
      </div>

      {user.is_demo ? (
        <DemoReadonlyBanner message="You can browse and filter assessments, but creating, editing, publishing, closing, archiving, duplicating and deleting assessments are disabled for demo accounts." />
      ) : null}

      <AssessmentsList
        initialData={data}
        initialFilters={filters}
        isDemo={user.is_demo}
      />
    </div>
  );
}
