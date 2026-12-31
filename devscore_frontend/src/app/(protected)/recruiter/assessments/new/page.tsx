import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";

import { AssessmentWizard } from "@/components/modules/assessments/assessment-wizard";
import { DemoReadonlyBanner } from "@/components/modules/profile/demo-readonly-banner";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { DEFAULT_PROBLEM_FILTERS, buildProblemListPath } from "@/lib/problem-query";
import { ApiError, serverFetch } from "@/lib/serverFetch";
import type { PaginatedData } from "@/types/api";
import type { AssessmentDetail } from "@/types/assessment";
import type { User } from "@/types/auth";
import type { ProblemListItem } from "@/types/problem";

export const metadata: Metadata = {
  title: "Assessment Builder",
  description:
    "Create or edit a timed assessment with ordered problems, scoring rules and publish checks.",
};

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function firstParam(value: string | string[] | undefined): string | null {
  if (Array.isArray(value)) {
    return value[0]?.trim() || null;
  }
  return value?.trim() || null;
}

export default async function NewAssessmentPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const rawId = firstParam(params.id);
  const assessmentId = rawId && UUID_PATTERN.test(rawId) ? rawId : null;
  if (rawId && !assessmentId) {
    notFound();
  }

  const problemsPath = buildProblemListPath(DEFAULT_PROBLEM_FILTERS);

  let assessment: AssessmentDetail | null = null;
  let problems: PaginatedData<ProblemListItem>;
  let user: User;
  try {
    if (assessmentId) {
      [assessment, problems, user] = await Promise.all([
        serverFetch<AssessmentDetail>(`/assessments/${assessmentId}`),
        serverFetch<PaginatedData<ProblemListItem>>(problemsPath),
        serverFetch<User>("/users/me"),
      ]);
    } else {
      [problems, user] = await Promise.all([
        serverFetch<PaginatedData<ProblemListItem>>(problemsPath),
        serverFetch<User>("/users/me"),
      ]);
    }
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.status === 401) {
        const next = assessmentId
          ? `/recruiter/assessments/new?id=${encodeURIComponent(assessmentId)}`
          : "/recruiter/assessments/new";
        redirect(`/login?next=${encodeURIComponent(next)}`);
      }
      if (error.status === 404 && assessmentId) {
        notFound();
      }
    }
    throw error;
  }

  const isEdit = assessment !== null;

  if (assessment && assessment.status !== "draft") {
    return (
      <div className="mx-auto max-w-3xl space-y-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Assessment cannot be edited
          </h1>
          <p className="text-muted-foreground">
            Only draft assessments can be edited. This assessment is{" "}
            {assessment.status}.
          </p>
        </div>
        {user.is_demo ? (
          <DemoReadonlyBanner message="Demo accounts are read-only." />
        ) : null}
        <Card>
          <CardHeader>
            <CardTitle>{assessment.title}</CardTitle>
            <CardDescription>
              Published, closed and archived assessments are locked. Duplicate
              the assessment to create an editable draft copy.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild>
              <Link href={`/recruiter/assessments/${assessment.id}`}>
                View assessment
              </Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          {isEdit ? "Edit draft assessment" : "New assessment"}
        </h1>
        <p className="text-muted-foreground">
          {isEdit
            ? "Update the draft details, questions and scoring rules before publishing."
            : "Build a timed assessment from your problem bank, review it and publish when ready."}
        </p>
      </div>

      {user.is_demo ? (
        <DemoReadonlyBanner message="You can explore the assessment builder, but saving and publishing are disabled for demo accounts." />
      ) : null}

      <AssessmentWizard
        initialAssessment={assessment}
        initialProblems={problems}
        isDemo={user.is_demo}
      />
    </div>
  );
}
