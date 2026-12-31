"use client";

import {
  keepPreviousData,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  AlertTriangle,
  ClipboardList,
  Copy,
  Eye,
  Loader2,
  Plus,
  RotateCw,
  Search,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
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
import { StatusBadge } from "@/components/shared/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  formatAssessmentDate,
  formatAssessmentDuration,
  formatAssessmentPoints,
  formatAssessmentStatusLabel,
} from "@/components/modules/assessments/assessment-formatters";
import { useDebounce } from "@/hooks/useDebounce";
import { useUrlFilters } from "@/hooks/useUrlFilters";
import { apiClient } from "@/lib/apiClient";
import { ApiError } from "@/lib/errors";
import {
  DEFAULT_ASSESSMENT_FILTERS,
  buildAssessmentListPath,
  hasActiveAssessmentFilters,
  parseAssessmentListFilters,
} from "@/lib/assessment-query";
import type { PaginatedData } from "@/types/api";
import {
  ASSESSMENT_SORT_FIELDS,
  ASSESSMENT_STATUSES,
  type AssessmentDetail,
  type AssessmentListItem,
  type AssessmentListFilters,
  type AssessmentSortField,
  type AssessmentStatus,
  type SortOrder,
} from "@/types/assessment";
import { SORT_ORDERS } from "@/types/problem";

interface AssessmentsListProps {
  initialData: PaginatedData<AssessmentListItem>;
  initialFilters: AssessmentListFilters;
  isDemo: boolean;
}

export function AssessmentsList({
  initialData,
  initialFilters,
  isDemo,
}: AssessmentsListProps) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { searchParams, setParams, clearParams } = useUrlFilters();
  const filters = parseAssessmentListFilters(searchParams);
  const initialPath = buildAssessmentListPath(initialFilters);
  const queryPath = buildAssessmentListPath(filters);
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

  const query = useQuery<PaginatedData<AssessmentListItem>>({
    queryKey: ["assessments", queryPath],
    queryFn: () =>
      apiClient<PaginatedData<AssessmentListItem>>(queryPath),
    initialData: isInitialQuery ? initialData : undefined,
    placeholderData: keepPreviousData,
  });

  const [deleteTarget, setDeleteTarget] = useState<AssessmentListItem | null>(
    null
  );
  const [duplicateTarget, setDuplicateTarget] =
    useState<AssessmentListItem | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [isDuplicating, setIsDuplicating] = useState(false);

  function handleClearFilters() {
    setSearchInput("");
    clearParams(["search", "status"]);
  }

  function handlePageChange(nextPage: number) {
    setParams({
      page: nextPage <= DEFAULT_ASSESSMENT_FILTERS.page ? null : nextPage,
    });
  }

  async function handleDelete() {
    if (!deleteTarget) {
      return;
    }
    const target = deleteTarget;
    setIsDeleting(true);
    try {
      await apiClient<Record<string, never>>(`/assessments/${target.id}`, {
        method: "DELETE",
      });
      toast.success("Assessment deleted.");
      setDeleteTarget(null);
      const isLastItemOnPage = (query.data?.items.length ?? 0) <= 1;
      if (isLastItemOnPage && filters.page > 1) {
        setParams({
          page: filters.page - 1 <= 1 ? null : filters.page - 1,
        });
      }
      await queryClient.invalidateQueries({ queryKey: ["assessments"] });
    } catch (error) {
      if (error instanceof ApiError) {
        toast.error(error.message);
        if (error.status === 404 || error.status === 409) {
          setDeleteTarget(null);
          await queryClient.invalidateQueries({ queryKey: ["assessments"] });
        }
      } else {
        toast.error("Could not delete the assessment. Please try again.");
      }
    } finally {
      setIsDeleting(false);
    }
  }

  async function handleDuplicate() {
    if (!duplicateTarget) {
      return;
    }
    const target = duplicateTarget;
    setIsDuplicating(true);
    try {
      const duplicated = await apiClient<AssessmentDetail>(
        `/assessments/${target.id}/duplicate`,
        {
          method: "POST",
          body: JSON.stringify({}),
        }
      );
      toast.success("Assessment duplicated.");
      setDuplicateTarget(null);
      await queryClient.invalidateQueries({ queryKey: ["assessments"] });
      router.push(`/recruiter/assessments/${duplicated.id}`);
      router.refresh();
    } catch (error) {
      if (error instanceof ApiError) {
        toast.error(error.message);
        if (error.status === 404) {
          setDuplicateTarget(null);
          await queryClient.invalidateQueries({
            queryKey: ["assessments"],
          });
        }
      } else {
        toast.error("Could not duplicate the assessment. Please try again.");
      }
    } finally {
      setIsDuplicating(false);
    }
  }

  const columns: DataTableColumn<AssessmentListItem>[] = [
    {
      key: "title",
      header: "Title",
      render: (assessment) => (
        <Link
          href={`/recruiter/assessments/${assessment.id}`}
          className="block min-w-48 max-w-72 truncate font-medium hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {assessment.title}
        </Link>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (assessment) => (
        <StatusBadge
          status={assessment.status}
          label={formatAssessmentStatusLabel(assessment.status)}
        />
      ),
    },
    {
      key: "questions",
      header: "Questions",
      className: "text-right tabular-nums",
      render: (assessment) => assessment.question_count,
    },
    {
      key: "scoring",
      header: "Scoring",
      render: (assessment) => (
        <div className="min-w-28 text-xs text-muted-foreground">
          <p className="font-medium text-foreground">
            {formatAssessmentPoints(assessment.total_points)}
          </p>
          <p>Pass mark: {assessment.pass_mark}</p>
        </div>
      ),
    },
    {
      key: "duration",
      header: "Duration",
      render: (assessment) => (
        <span className="whitespace-nowrap text-sm">
          {formatAssessmentDuration(assessment.duration_minutes)}
        </span>
      ),
    },
    {
      key: "shuffle",
      header: "Shuffle",
      render: (assessment) => {
        const flags = [
          assessment.shuffle_questions ? "Questions" : null,
          assessment.shuffle_options ? "Options" : null,
        ].filter((flag): flag is string => flag !== null);
        return flags.length === 0 ? (
          <span className="text-sm text-muted-foreground">—</span>
        ) : (
          <span className="text-sm">{flags.join(" + ")}</span>
        );
      },
    },
    {
      key: "updated_at",
      header: "Updated",
      render: (assessment) => (
        <time
          dateTime={assessment.updated_at}
          className="whitespace-nowrap text-sm text-muted-foreground"
        >
          {formatAssessmentDate(assessment.updated_at)}
        </time>
      ),
    },
    {
      key: "actions",
      header: <span className="sr-only">Actions</span>,
      className: "text-right",
      render: (assessment) => (
        <div className="flex items-center justify-end gap-1">
          <Button asChild variant="ghost" size="sm">
            <Link
              href={`/recruiter/assessments/${assessment.id}`}
              aria-label={`View ${assessment.title}`}
            >
              <Eye className="size-4" aria-hidden="true" />
              View
            </Link>
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={isDemo}
            title={isDemo ? "Demo accounts are read-only" : undefined}
            aria-label={`Duplicate ${assessment.title}`}
            onClick={() => setDuplicateTarget(assessment)}
          >
            <Copy className="size-4" aria-hidden="true" />
            Duplicate
          </Button>
          {assessment.status === "draft" ? (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="text-destructive hover:text-destructive"
              disabled={isDemo}
              title={isDemo ? "Demo accounts are read-only" : undefined}
              aria-label={`Delete ${assessment.title}`}
              onClick={() => setDeleteTarget(assessment)}
            >
              <Trash2 className="size-4" aria-hidden="true" />
              Delete
            </Button>
          ) : null}
        </div>
      ),
    },
  ];

  const data = query.data;
  const items = data?.items ?? [];
  const hasFilters = hasActiveAssessmentFilters(filters);
  const showInitialSkeleton = !data && !query.isError;
  const showPlaceholderSkeleton = Boolean(
    data && query.isPlaceholderData && items.length === 0
  );
  const showSkeleton = showInitialSkeleton || showPlaceholderSkeleton;
  const showResults = Boolean(data) && !showPlaceholderSkeleton;
  const errorMessage =
    query.error instanceof ApiError
      ? query.error.message
      : "Unable to load assessments. Please try again.";

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="grid gap-4 p-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="assessments-search">Search</Label>
            <SearchInput
              id="assessments-search"
              value={searchInput}
              onChange={setSearchInput}
              placeholder="Search title or instructions..."
              aria-label="Search assessments"
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="assessments-status">Status</Label>
            <Select
              id="assessments-status"
              value={filters.status}
              onChange={(event) => {
                const value = event.target.value as AssessmentStatus | "";
                setParams({ status: value || null, page: null });
              }}
            >
              <option value="">All statuses</option>
              {ASSESSMENT_STATUSES.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="assessments-sort">Sort by</Label>
            <Select
              id="assessments-sort"
              value={filters.sortBy}
              onChange={(event) => {
                const value = event.target.value as AssessmentSortField;
                setParams({
                  sortBy:
                    value === DEFAULT_ASSESSMENT_FILTERS.sortBy ? null : value,
                  page: null,
                });
              }}
            >
              {ASSESSMENT_SORT_FIELDS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="assessments-order">Order</Label>
            <Select
              id="assessments-order"
              value={filters.order}
              onChange={(event) => {
                const value = event.target.value as SortOrder;
                setParams({
                  order: value === DEFAULT_ASSESSMENT_FILTERS.order ? null : value,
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
            <p className="text-sm font-medium">Could not load assessments</p>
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
          <span className="sr-only">Loading assessments...</span>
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
              {data.meta.total === 1 ? "assessment" : "assessments"}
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
                  title="No assessments on this page"
                  description="The requested page is beyond the available results."
                  icon={<ClipboardList className="size-8" aria-hidden="true" />}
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
                  title="No assessments match these filters"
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
                  title="No assessments yet"
                  description={
                    isDemo
                      ? "Demo accounts can browse assessments, but creating assessments is disabled."
                      : "Combine problems from your bank into a timed assessment with a pass mark and publish it when ready."
                  }
                  icon={<ClipboardList className="size-8" aria-hidden="true" />}
                  action={
                    !isDemo ? (
                      <Button asChild>
                        <Link href="/recruiter/assessments/new">
                          <Plus className="size-4" aria-hidden="true" />
                          Create your first assessment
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
                getRowKey={(assessment) => assessment.id}
              />
            )}
          </div>

          {data.meta.total > 0 && items.length > 0 ? (
            <Pagination
              meta={data.meta}
              onPageChange={handlePageChange}
              itemLabel="assessments"
              isFetching={query.isFetching}
            />
          ) : null}
        </>
      ) : null}

      <ConfirmDialog
        open={duplicateTarget !== null}
        onOpenChange={(open) => {
          if (!open && !isDuplicating) {
            setDuplicateTarget(null);
          }
        }}
        title="Duplicate assessment?"
        description={
          duplicateTarget
            ? `Create a new draft copy of "${duplicateTarget.title}"? You can edit the copy before publishing it.`
            : ""
        }
        confirmLabel="Duplicate assessment"
        isPending={isDuplicating}
        onConfirm={handleDuplicate}
      />

      <ConfirmDialog
        open={deleteTarget !== null}
        onOpenChange={(open) => {
          if (!open && !isDeleting) {
            setDeleteTarget(null);
          }
        }}
        title="Delete assessment?"
        description={
          deleteTarget
            ? `Delete the draft "${deleteTarget.title}"? This removes it from your assessments.`
            : ""
        }
        confirmLabel="Delete assessment"
        variant="destructive"
        isPending={isDeleting}
        onConfirm={handleDelete}
      />
    </div>
  );
}
