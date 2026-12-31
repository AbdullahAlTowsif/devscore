"use client";

import {
  keepPreviousData,
  useQuery,
} from "@tanstack/react-query";
import {
  AlertTriangle,
  BookOpen,
  Loader2,
  Plus,
  RotateCw,
  Search,
} from "lucide-react";
import { useState } from "react";

import {
  DifficultyBadge,
  ProblemTypeBadge,
} from "@/components/modules/problems/problem-type-badge";
import { EmptyState } from "@/components/shared/empty-state";
import { Pagination } from "@/components/shared/pagination";
import { SearchInput } from "@/components/shared/search-input";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useDebounce } from "@/hooks/useDebounce";
import { apiClient } from "@/lib/apiClient";
import { ApiError } from "@/lib/errors";
import {
  DEFAULT_PROBLEM_FILTERS,
  buildProblemListPath,
  hasActiveProblemFilters,
} from "@/lib/problem-query";
import type { PaginatedData } from "@/types/api";
import {
  DIFFICULTIES,
  PROBLEM_TYPES,
  type Difficulty,
  type ProblemListItem,
  type ProblemListFilters,
  type ProblemType,
} from "@/types/problem";
import { MAX_ASSESSMENT_QUESTIONS } from "@/types/assessment";

interface ProblemPickerProps {
  initialData: PaginatedData<ProblemListItem>;
  selectedProblemIds: string[];
  disabled: boolean;
  onAdd: (problem: ProblemListItem) => void;
}

export function ProblemPicker({
  initialData,
  selectedProblemIds,
  disabled,
  onAdd,
}: ProblemPickerProps) {
  const [searchInput, setSearchInput] = useState("");
  const debouncedSearch = useDebounce(searchInput, 300);
  const [filters, setFilters] = useState<ProblemListFilters>({
    ...DEFAULT_PROBLEM_FILTERS,
  });
  const [syncedSearch, setSyncedSearch] = useState("");

  const normalizedSearch = debouncedSearch.trim();
  if (normalizedSearch !== syncedSearch) {
    setSyncedSearch(normalizedSearch);
    setFilters((previous) => ({
      ...previous,
      search: normalizedSearch,
      page: 1,
    }));
  }

  const queryPath = buildProblemListPath(filters);
  const initialPath = buildProblemListPath(DEFAULT_PROBLEM_FILTERS);
  const isInitialQuery = queryPath === initialPath;

  const query = useQuery<PaginatedData<ProblemListItem>>({
    queryKey: ["problems", "picker", queryPath],
    queryFn: () =>
      apiClient<PaginatedData<ProblemListItem>>(queryPath),
    initialData: isInitialQuery ? initialData : undefined,
    placeholderData: keepPreviousData,
  });

  const selectedSet = new Set(selectedProblemIds);
  const limitReached = selectedProblemIds.length >= MAX_ASSESSMENT_QUESTIONS;
  const hasFilters = hasActiveProblemFilters(filters);
  const data = query.data;
  const items = data?.items ?? [];
  const errorMessage =
    query.error instanceof ApiError
      ? query.error.message
      : "Unable to load problems. Please try again.";

  function handleClearFilters() {
    setSearchInput("");
    setFilters({ ...DEFAULT_PROBLEM_FILTERS });
  }

  function handleAdd(problem: ProblemListItem) {
    if (
      disabled ||
      selectedSet.has(problem.id) ||
      limitReached
    ) {
      return;
    }
    onAdd(problem);
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Add problems</CardTitle>
        <CardDescription>
          Browse your problem bank and add problems to this assessment.
          Problems can be added once; use the selected list above to reorder or
          remove them.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="picker-search">Search problems</Label>
            <SearchInput
              id="picker-search"
              value={searchInput}
              onChange={setSearchInput}
              placeholder="Search title, statement or tags..."
              aria-label="Search problems to add"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="picker-type">Type</Label>
            <Select
              id="picker-type"
              value={filters.type}
              onChange={(event) =>
                setFilters((previous) => ({
                  ...previous,
                  type: event.target.value as ProblemType | "",
                  page: 1,
                }))
              }
            >
              <option value="">All types</option>
              {PROBLEM_TYPES.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="picker-difficulty">Difficulty</Label>
            <Select
              id="picker-difficulty"
              value={filters.difficulty}
              onChange={(event) =>
                setFilters((previous) => ({
                  ...previous,
                  difficulty: event.target.value as Difficulty | "",
                  page: 1,
                }))
              }
            >
              <option value="">All difficulties</option>
              {DIFFICULTIES.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm text-muted-foreground">
            {data
              ? `${data.meta.total} ${data.meta.total === 1 ? "problem" : "problems"} in your bank`
              : "Loading problems..."}
          </p>
          <div className="flex items-center gap-2">
            {query.isFetching ? (
              <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
                Updating...
              </span>
            ) : null}
            {hasFilters ? (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleClearFilters}
              >
                Clear filters
              </Button>
            ) : null}
          </div>
        </div>

        {query.isError ? (
          <div
            role="alert"
            className="flex flex-col gap-3 rounded-lg border border-destructive/40 bg-destructive/10 p-4 sm:flex-row sm:items-center"
          >
            <AlertTriangle
              className="size-5 shrink-0 text-destructive"
              aria-hidden="true"
            />
            <div className="flex-1 space-y-1">
              <p className="text-sm font-medium">Could not load problems</p>
              <p className="text-sm text-muted-foreground">{errorMessage}</p>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={query.isFetching}
              onClick={() => void query.refetch()}
            >
              <RotateCw
                className={query.isFetching ? "size-4 animate-spin" : "size-4"}
                aria-hidden="true"
              />
              Try again
            </Button>
          </div>
        ) : null}

        {!data && !query.isError ? (
          <div
            role="status"
            aria-live="polite"
            className="space-y-3 rounded-lg border p-4"
          >
            <span className="sr-only">Loading problems...</span>
            {Array.from({ length: 4 }, (_, index) => (
              <div key={index} className="flex items-center gap-3">
                <Skeleton className="h-5 flex-1" />
                <Skeleton className="h-5 w-20" />
                <Skeleton className="h-8 w-16" />
              </div>
            ))}
          </div>
        ) : null}

        {data && items.length === 0 ? (
          data.meta.total > 0 ? (
            <EmptyState
              title="No problems on this page"
              description="The requested page is beyond the available results."
              icon={<BookOpen className="size-8" aria-hidden="true" />}
              action={
                <Button
                  type="button"
                  variant="outline"
                  onClick={() =>
                    setFilters((previous) => ({ ...previous, page: 1 }))
                  }
                >
                  Go to first page
                </Button>
              }
            />
          ) : hasFilters ? (
            <EmptyState
              title="No problems match these filters"
              description="Try a different search term or clear the filters."
              icon={<Search className="size-8" aria-hidden="true" />}
              action={
                <Button
                  type="button"
                  variant="outline"
                  onClick={handleClearFilters}
                >
                  Clear filters
                </Button>
              }
            />
          ) : (
            <EmptyState
              title="Your problem bank is empty"
              description="Create problems in the problem bank before adding them to an assessment."
              icon={<BookOpen className="size-8" aria-hidden="true" />}
            />
          )
        ) : null}

        {data && items.length > 0 ? (
          <>
            <div
              aria-busy={query.isFetching}
              className={
                query.isFetching
                  ? "opacity-60 transition-opacity"
                  : "transition-opacity"
              }
            >
              <ul className="divide-y rounded-lg border">
                {items.map((problem) => {
                  const alreadyAdded = selectedSet.has(problem.id);
                  const addDisabled =
                    disabled || alreadyAdded || limitReached;
                  return (
                    <li
                      key={problem.id}
                      className="flex flex-col gap-3 p-3 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="min-w-0 space-y-1.5">
                        <p className="truncate font-medium">{problem.title}</p>
                        <div className="flex flex-wrap items-center gap-2">
                          <ProblemTypeBadge type={problem.type} />
                          <DifficultyBadge difficulty={problem.difficulty} />
                          <Badge variant="outline">
                            {problem.points}{" "}
                            {problem.points === 1 ? "pt" : "pts"}
                          </Badge>
                          {problem.tags.slice(0, 2).map((tag) => (
                            <Badge key={tag.id} variant="secondary">
                              {tag.name}
                            </Badge>
                          ))}
                          {problem.tags.length > 2 ? (
                            <Badge variant="secondary">
                              +{problem.tags.length - 2}
                            </Badge>
                          ) : null}
                        </div>
                      </div>
                      <Button
                        type="button"
                        variant={alreadyAdded ? "secondary" : "outline"}
                        size="sm"
                        disabled={addDisabled}
                        title={
                          disabled
                            ? "Demo accounts are read-only"
                            : alreadyAdded
                              ? "This problem is already in the assessment"
                              : limitReached
                                ? `An assessment can include at most ${MAX_ASSESSMENT_QUESTIONS} questions`
                                : undefined
                        }
                        aria-label={
                          alreadyAdded
                            ? `${problem.title} is already added`
                            : `Add ${problem.title}`
                        }
                        onClick={() => handleAdd(problem)}
                      >
                        <Plus className="size-4" aria-hidden="true" />
                        {alreadyAdded ? "Added" : "Add"}
                      </Button>
                    </li>
                  );
                })}
              </ul>
            </div>

            {data.meta.total > 0 ? (
              <Pagination
                meta={data.meta}
                onPageChange={(page) =>
                  setFilters((previous) => ({ ...previous, page }))
                }
                itemLabel="problems"
                isFetching={query.isFetching}
              />
            ) : null}
          </>
        ) : null}
      </CardContent>
    </Card>
  );
}
