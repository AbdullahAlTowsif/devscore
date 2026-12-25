import type { Metadata } from "next";
import { Plus } from "lucide-react";
import Link from "next/link";
import { redirect } from "next/navigation";

import { ProblemsList } from "@/components/modules/problems/problems-list";
import { DemoReadonlyBanner } from "@/components/modules/profile/demo-readonly-banner";
import { Button } from "@/components/ui/button";
import { ApiError, serverFetch } from "@/lib/serverFetch";
import {
  buildProblemListPath,
  parseProblemListFilters,
} from "@/lib/problem-query";
import type { User } from "@/types/auth";
import type { PaginatedData } from "@/types/api";
import type { ProblemListItem, Tag } from "@/types/problem";

export const metadata: Metadata = {
  title: "Problem Bank",
  description:
    "Create, organize and manage coding, multiple-choice and written problems for your assessments.",
};

type ProblemsSearchParams = Record<string, string | string[] | undefined>;

export default async function RecruiterProblemsPage({
  searchParams,
}: {
  searchParams: Promise<ProblemsSearchParams>;
}) {
  const resolvedSearchParams = await searchParams;
  const filters = parseProblemListFilters(resolvedSearchParams);
  const queryPath = buildProblemListPath(filters);

  let data: PaginatedData<ProblemListItem>;
  let tags: Tag[];
  let user: User;
  try {
    [data, tags, user] = await Promise.all([
      serverFetch<PaginatedData<ProblemListItem>>(queryPath),
      serverFetch<Tag[]>("/tags"),
      serverFetch<User>("/users/me"),
    ]);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      redirect(`/login?next=${encodeURIComponent("/recruiter/problems")}`);
    }
    throw error;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Problem bank</h1>
          <p className="text-muted-foreground">
            Create and manage coding, multiple-choice and written problems for
            your assessments.
          </p>
        </div>
        {user.is_demo ? (
          <Button
            type="button"
            disabled
            title="Demo accounts are read-only"
          >
            <Plus className="size-4" aria-hidden="true" />
            New problem
          </Button>
        ) : (
          <Button asChild>
            <Link href="/recruiter/problems/new">
              <Plus className="size-4" aria-hidden="true" />
              New problem
            </Link>
          </Button>
        )}
      </div>

      {user.is_demo ? (
        <DemoReadonlyBanner message="You can browse and filter this problem bank, but creating, editing and deleting problems are disabled for demo accounts." />
      ) : null}

      <ProblemsList
        initialData={data}
        initialFilters={filters}
        initialTags={tags}
        isDemo={user.is_demo}
      />
    </div>
  );
}
