import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";

import { AssessmentDetail } from "@/components/modules/assessments/assessment-detail";
import { DemoReadonlyBanner } from "@/components/modules/profile/demo-readonly-banner";
import { ApiError, serverFetch } from "@/lib/serverFetch";
import type { AssessmentDetail as AssessmentDetailData } from "@/types/assessment";
import type { User } from "@/types/auth";

export const metadata: Metadata = {
  title: "Assessment",
  description:
    "Review an assessment's details, questions, scoring and status actions.",
};

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export default async function AssessmentDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  if (!UUID_PATTERN.test(id)) {
    notFound();
  }

  let assessment: AssessmentDetailData;
  let user: User;
  try {
    [assessment, user] = await Promise.all([
      serverFetch<AssessmentDetailData>(`/assessments/${id}`),
      serverFetch<User>("/users/me"),
    ]);
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.status === 401) {
        redirect(
          `/login?next=${encodeURIComponent(`/recruiter/assessments/${id}`)}`
        );
      }
      if (error.status === 404) {
        notFound();
      }
    }
    throw error;
  }

  return (
    <div className="space-y-6">
      {user.is_demo ? (
        <DemoReadonlyBanner message="You can review this assessment, including its questions and test cases, but publishing, closing, archiving, duplicating, deleting and editing are disabled for demo accounts." />
      ) : null}
      <AssessmentDetail assessment={assessment} isDemo={user.is_demo} />
    </div>
  );
}
