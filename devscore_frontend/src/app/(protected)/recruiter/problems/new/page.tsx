import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";

import { ProblemForm } from "@/components/modules/problems/problem-form";
import { DemoReadonlyBanner } from "@/components/modules/profile/demo-readonly-banner";
import { ApiError, serverFetch } from "@/lib/serverFetch";
import type { User } from "@/types/auth";
import type { Problem, Tag } from "@/types/problem";

export const metadata: Metadata = {
  title: "Problem Builder",
  description: "Create or edit a coding, multiple-choice or written problem.",
};

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function firstParam(value: string | string[] | undefined): string | null {
  if (Array.isArray(value)) {
    return value[0]?.trim() || null;
  }
  return value?.trim() || null;
}

export default async function NewProblemPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const rawId = firstParam(params.id);
  const problemId = rawId && UUID_PATTERN.test(rawId) ? rawId : null;
  if (rawId && !problemId) {
    notFound();
  }

  let tags: Tag[];
  let user: User;
  let problem: Problem | null = null;
  try {
    if (problemId) {
      [problem, tags, user] = await Promise.all([
        serverFetch<Problem>(`/problems/${problemId}`),
        serverFetch<Tag[]>("/tags"),
        serverFetch<User>("/users/me"),
      ]);
    } else {
      [tags, user] = await Promise.all([
        serverFetch<Tag[]>("/tags"),
        serverFetch<User>("/users/me"),
      ]);
    }
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.status === 401) {
        const next = problemId
          ? `/recruiter/problems/new?id=${encodeURIComponent(problemId)}`
          : "/recruiter/problems/new";
        redirect(`/login?next=${encodeURIComponent(next)}`);
      }
      if (error.status === 404 && problemId) {
        notFound();
      }
    }
    throw error;
  }

  const isEdit = problem !== null;

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          {isEdit ? "Edit problem" : "New problem"}
        </h1>
        <p className="text-muted-foreground">
          {isEdit
            ? "Update the problem details, settings and test cases."
            : "Add a coding, multiple-choice or written problem to your company problem bank."}
        </p>
      </div>

      {user.is_demo ? (
        <DemoReadonlyBanner message="You can explore this problem builder, but saving changes is disabled for demo accounts." />
      ) : null}

      <ProblemForm
        initialProblem={problem}
        tags={tags}
        disabled={user.is_demo}
      />
    </div>
  );
}
