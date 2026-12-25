"use client";

import {
  keepPreviousData,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  AlertTriangle,
  BookOpen,
  Loader2,
  Pencil,
  Plus,
  RotateCw,
  Search,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import {
  DataTable,
  type DataTableColumn,
} from "@/components/shared/data-table";
import { EmptyState } from "@/components/shared/empty-state";
import { Pagination } from "@/components/shared/pagination";
import { SearchInput } from "@/components/shared/search-input";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useDebounce } from "@/hooks/useDebounce";
import { useUrlFilters } from "@/hooks/useUrlFilters";
import { apiClient } from "@/lib/apiClient";
import { ApiError } from "@/lib/errors";
import {
  DEFAULT_PROBLEM_FILTERS,
  buildProblemListPath,
  hasActiveProblemFilters,
  parseProblemListFilters,
} from "@/lib/problem-query";
import {
  DifficultyBadge,
  ProblemTypeBadge,
} from "@/components/modules/problems/problem-type-badge";
import type { PaginatedData } from "@/types/api";
import {
  DIFFICULTIES,
  PROBLEM_SORT_FIELDS,
  PROBLEM_TYPES,
  SORT_ORDERS,
  type Difficulty,
  type ProblemListItem,
  type ProblemListFilters,
  type ProblemSortField,
  type ProblemType,
  type SortOrder,
  type Tag,
} from "@/types/problem";

const DATE_FORMATTER = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  year: "numeric",
  timeZone: "UTC",
});

function formatProblemDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : DATE_FORMATTER.format(date);
}

interface ProblemsListProps {
  initialData: PaginatedData<ProblemListItem>;
  initialFilters: ProblemListFilters;
  initialTags: Tag[];
  isDemo: boolean;
}

export function ProblemsList({
  initialData,
  initialFilters,
  initialTags,
  isDemo,
}: ProblemsListProps) {
  const queryClient = useQueryClient();
  const { searchParams, setParams, clearParams } = useUrlFilters();
  const filters = parseProblemListFilters(searchParams);
  const initialPath = buildProblemListPath(initialFilters);
  const queryPath = buildProblemListPath(filters);
  const isInitialQuery = queryPath === initialPath;

  const [searchInput, setSearchInput] = useState(initialFilters.search);
  const [syncedUrlSearch, setSyncedUrlSearch] = useState(
    initialFilters.search
  );
  const debouncedSearch = useDebounce(searchInput, 300);
  const normalizedSearch = debouncedSearch.trim();
  const urlSearchRef = useRef(filters.search);

  if (filters.search !== syncedUrlSearch) {
    setSyncedUrlSearch(filters.search);
    if (filters.search !== normalizedSearch) {
      setSearchInput(filters.search);
    }
  }

  useEffect(() => {
    urlSearchRef.current = filters.search;
  }, [filters.search]);

  useEffect(() => {
    if (normalizedSearch === urlSearchRef.current) {
      return;
    }
    setParams({ search: normalizedSearch || null, page: null });
  }, [normalizedSearch, setParams]);

  const query = useQuery<PaginatedData<ProblemListItem>>({
    queryKey: ["problems", queryPath],
    queryFn: () => apiClient<PaginatedData<ProblemListItem>>(queryPath),
    initialData: isInitialQuery ? initialData : undefined,
    placeholderData: keepPreviousData,
  });

  const [deleteTarget, setDeleteTarget] = useState<ProblemListItem | null>(
    null
  );
  const [isDeleting, setIsDeleting] = useState(false);

  function handleClearFilters() {
    setSearchInput("");
    clearParams(["search", "type", "difficulty", "tag", "page"]);
  }

  function handlePageChange(nextPage: number) {
    setParams({
      page: nextPage <= DEFAULT_PROBLEM_FILTERS.page ? null : nextPage,
    });
  }

  async function handleDelete() {
    if (!deleteTarget) {
      return;
    }
    const target = deleteTarget;
    setIsDeleting(true);
    try {
      await apiClient<Record<string, never>>(`/problems/${target.id}`, {
        method: "DELETE",
      });
      toast.success("Problem deleted.");
      setDeleteTarget(null);
      const isLastItemOnPage = (query.data?.items.length ?? 0) <= 1;
      if (isLastItemOnPage && filters.page > 1) {
        setParams({
          page: filters.page - 1 <= 1 ? null : filters.page - 1,
        });
      }
      await queryClient.invalidateQueries({ queryKey: ["problems"] });
    } catch (error) {
      if (error instanceof ApiError) {
        toast.error(error.message);
        if (error.status === 404) {
          setDeleteTarget(null);
          await queryClient.invalidateQueries({ queryKey: ["problems"] });
        }
      } else {
        toast.error("Could not delete the problem. Please try again.");
      }
    } finally {
      setIsDeleting(false);
    }
  }

  const columns: DataTableColumn<ProblemListItem>[] = [
    {
      key: "title",
      header: "Title",
      render: (problem) => (
        <Link
          href={`/recruiter/problems/new?id=${problem.id}`}
          className="block min-w-56 max-w-80 truncate font-medium hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {problem.title}
        </Link>
      ),
    },
    {
      key: "type",
      header: "Type",
      render: (problem) => <ProblemTypeBadge type={problem.type} />,
    },
    {
      key: "difficulty",
      header: "Difficulty",
      render: (problem) => <DifficultyBadge difficulty={problem.difficulty} />,
    },
    {
      key: "points",
      header: "Points",
      className: "text-right tabular-nums",
      render: (problem) => problem.points,
    },
    {
      key: "tags",
      header: "Tags",
      render: (problem) =>
        problem.tags.length === 0 ? (
          <span className="text-sm text-muted-foreground">—</span>
        ) : (
          <div className="flex max-w-56 flex-wrap gap-1">
            {problem.tags.slice(0, 2).map((tag) => (
              <Badge key={tag.id} variant="secondary">
                {tag.name}
              </Badge>
            ))}
            {problem.tags.length > 2 ? (
              <Badge variant="outline">+{problem.tags.length - 2}</Badge>
            ) : null}
          </div>
        ),
    },
    {
      key: "structure",
      header: "Cases / options",
      render: (problem) => {
        if (problem.type === "coding") {
          return (
            <div className="min-w-36 text-xs text-muted-foreground">
              <p className="font-medium text-foreground">
                {problem.test_case_count}{" "}
                {problem.test_case_count === 1 ? "case" : "cases"}
              </p>
              <p>
                {problem.sample_test_case_count} sample ·{" "}
                {problem.hidden_test_case_count} hidden
              </p>
            </div>
          );
        }
        if (problem.type === "mcq") {
          return (
            <span className="whitespace-nowrap text-sm">
              {problem.option_count}{" "}
              {problem.option_count === 1 ? "option" : "options"}
            </span>
          );
        }
        return <span className="text-sm text-muted-foreground">—</span>;
      },
    },
    {
      key: "updated_at",
      header: "Updated",
      render: (problem) => (
        <time
          dateTime={problem.updated_at}
          className="whitespace-nowrap text-sm text-muted-foreground"
        >
          {formatProblemDate(problem.updated_at)}
        </time>
      ),
    },
    {
      key: "actions",
      header: <span className="sr-only">Actions</span>,
      className: "text-right",
      render: (problem) => (
        <div className="flex items-center justify-end gap-1">
          <Button asChild variant="ghost" size="sm">
            <Link
              href={`/recruiter/problems/new?id=${problem.id}`}
              aria-label={`Edit ${problem.title}`}
            >
              <Pencil className="size-4" aria-hidden="true" />
              Edit
            </Link>
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="text-destructive hover:text-destructive"
            disabled={isDemo}
            title={isDemo ? "Demo accounts are read-only" : undefined}
            aria-label={`Delete ${problem.title}`}
            onClick={() => setDeleteTarget(problem)}
          >
            <Trash2 className="size-4" aria-hidden="true" />
            Delete
          </Button>
        </div>
      ),
    },
  ];

  const data = query.data;
  const items = data?.items ?? [];
  const hasFilters = hasActiveProblemFilters(filters);
  const showInitialSkeleton = !data && !query.isError;
  const showPlaceholderSkeleton = Boolean(
    data && query.isPlaceholderData && items.length === 0
  );
  const showSkeleton = showInitialSkeleton || showPlaceholderSkeleton;
  const showResults = Boolean(data) && !showPlaceholderSkeleton;
  const errorMessage =
    query.error instanceof ApiError
      ? query.error.message
      : "Unable to load problems. Please try again.";

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="grid gap-4 p-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="problems-search">Search</Label>
            <SearchInput
              id="problems-search"
              value={searchInput}
              onChange={setSearchInput}
              placeholder="Search title, statement or tags..."
              aria-label="Search problems"
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="problems-type">Type</Label>
            <Select
              id="problems-type"
              value={filters.type}
              onChange={(event) => {
                const value = event.target.value as ProblemType | "";
                setParams({ type: value || null, page: null });
              }}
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
            <Label htmlFor="problems-difficulty">Difficulty</Label>
            <Select
              id="problems-difficulty"
              value={filters.difficulty}
              onChange={(event) => {
                const value = event.target.value as Difficulty | "";
                setParams({ difficulty: value || null, page: null });
              }}
            >
              <option value="">All difficulties</option>
              {DIFFICULTIES.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="problems-tag">Tag</Label>
            <Select
              id="problems-tag"
              value={filters.tag}
              onChange={(event) =>
                setParams({ tag: event.target.value || null, page: null })
              }
            >
              <option value="">All tags</option>
              {filters.tag &&
              !initialTags.some((tag) => tag.id === filters.tag) ? (
                <option value={filters.tag}>Selected tag</option>
              ) : null}
              {initialTags.map((tag) => (
                <option key={tag.id} value={tag.id}>
                  {tag.name}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="problems-sort">Sort by</Label>
            <Select
              id="problems-sort"
              value={filters.sortBy}
              onChange={(event) => {
                const value = event.target.value as ProblemSortField;
                setParams({
                  sortBy:
                    value === DEFAULT_PROBLEM_FILTERS.sortBy ? null : value,
                  page: null,
                });
              }}
            >
              {PROBLEM_SORT_FIELDS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="problems-order">Order</Label>
            <Select
              id="problems-order"
              value={filters.order}
              onChange={(event) => {
                const value = event.target.value as SortOrder;
                setParams({
                  order: value === DEFAULT_PROBLEM_FILTERS.order ? null : value,
                  page: null,
                });
              }}
            >
              {SORT_ORDERS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </div>

          <div className="flex items-end">
            {hasFilters ? (
              <Button
                type="button"
                variant="outline"
                onClick={handleClearFilters}
              >
                Clear filters
              </Button>
            ) : null}
          </div>
        </CardContent>
      </Card>

      {query.isError ? (
        <div
          role="alert"
          className="flex flex-col gap-3 rounded-xl border border-destructive/40 bg-destructive/10 p-4 sm:flex-row sm:items-center"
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
              className={
                query.isFetching ? "size-4 animate-spin" : "size-4"
              }
              aria-hidden="true"
            />
            Try again
          </Button>
        </div>
      ) : null}

      {showSkeleton ? (
        <div
          role="status"
          aria-live="polite"
          className="space-y-4 rounded-xl border p-4"
        >
          <span className="sr-only">Loading problems...</span>
          {Array.from({ length: 4 }, (_, index) => (
            <div key={index} className="flex items-center gap-4">
              <Skeleton className="h-5 flex-1" />
              <Skeleton className="hidden h-5 w-20 sm:block" />
              <Skeleton className="hidden h-5 w-24 sm:block" />
              <Skeleton className="h-5 w-16" />
            </div>
          ))}
        </div>
      ) : null}

      {showResults && data ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm text-muted-foreground">
              {data.meta.total}{" "}
              {data.meta.total === 1 ? "problem" : "problems"}
            </p>
            {query.isFetching ? (
              <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
                Updating...
              </span>
            ) : null}
          </div>

          <div
            aria-busy={query.isFetching}
            className={
              query.isFetching
                ? "opacity-60 transition-opacity"
                : "transition-opacity"
            }
          >
            {items.length === 0 ? (
              data.meta.total > 0 ? (
                <EmptyState
                  title="No problems on this page"
                  description="The requested page is beyond the available results."
                  icon={
                    <BookOpen className="size-8" aria-hidden="true" />
                  }
                  action={
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => setParams({ page: null })}
                    >
                      Go to first page
                    </Button>
                  }
                />
              ) : hasFilters ? (
                <EmptyState
                  title="No problems match these filters"
                  description="Try a different search term or clear one or more filters."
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
                  description={
                    isDemo
                      ? "Demo accounts can browse the problem bank, but adding problems is disabled."
                      : "Create coding, multiple-choice or written problems to reuse across your assessments."
                  }
                  icon={<BookOpen className="size-8" aria-hidden="true" />}
                  action={
                    !isDemo ? (
                      <Button asChild>
                        <Link href="/recruiter/problems/new">
                          <Plus className="size-4" aria-hidden="true" />
                          Create your first problem
                        </Link>
                      </Button>
                    ) : undefined
                  }
                />
              )
            ) : (
              <DataTable
                columns={columns}
                data={items}
                getRowKey={(problem) => problem.id}
              />
            )}
          </div>

          {data.meta.total > 0 && items.length > 0 ? (
            <Pagination
              meta={data.meta}
              onPageChange={handlePageChange}
              itemLabel="problems"
              isFetching={query.isFetching}
            />
          ) : null}
        </>
      ) : null}

      <ConfirmDialog
        open={deleteTarget !== null}
        onOpenChange={(open) => {
          if (!open && !isDeleting) {
            setDeleteTarget(null);
          }
        }}
        title="Delete problem?"
        description={
          deleteTarget
            ? `Delete "${deleteTarget.title}"? It will be removed from your problem bank and will no longer be available for new assessments.`
            : ""
        }
        confirmLabel="Delete problem"
        variant="destructive"
        isPending={isDeleting}
        onConfirm={handleDelete}
      />
    </div>
  );
}
