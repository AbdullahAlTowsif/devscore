import {
  ASSESSMENT_SORT_FIELDS,
  ASSESSMENT_STATUSES,
  type AssessmentListFilters,
  type AssessmentSortField,
  type AssessmentStatus,
  type SortOrder,
} from "@/types/assessment";
import { SORT_ORDERS } from "@/types/problem";

export const DEFAULT_ASSESSMENT_FILTERS: AssessmentListFilters = {
  search: "",
  status: "",
  sortBy: "createdAt",
  order: "desc",
  page: 1,
  limit: 10,
};

type SearchParamsSource =
  | URLSearchParams
  | Record<string, string | string[] | undefined>;

const STATUS_VALUES = new Set<string>(
  ASSESSMENT_STATUSES.map((item) => item.value)
);
const SORT_FIELD_VALUES = new Set<string>(
  ASSESSMENT_SORT_FIELDS.map((item) => item.value)
);
const SORT_ORDER_VALUES = new Set<string>(
  SORT_ORDERS.map((item) => item.value)
);

function readParam(source: SearchParamsSource, key: string): string | undefined {
  if (source instanceof URLSearchParams) {
    return source.get(key) ?? undefined;
  }
  const value = source[key];
  if (Array.isArray(value)) {
    return value[0];
  }
  return value;
}

function parsePositiveInt(
  value: string | undefined,
  fallback: number,
  min = 1,
  max = Number.MAX_SAFE_INTEGER
): number {
  if (!value || !/^\d+$/.test(value)) {
    return fallback;
  }
  const parsed = Number(value);
  if (!Number.isSafeInteger(parsed) || parsed < min || parsed > max) {
    return fallback;
  }
  return parsed;
}

export function parseAssessmentListFilters(
  source: SearchParamsSource
): AssessmentListFilters {
  const search = (readParam(source, "search") ?? "").trim().slice(0, 200);
  const status = readParam(source, "status") ?? "";
  const sortBy = readParam(source, "sortBy") ?? "";
  const order = readParam(source, "order") ?? "";

  return {
    search,
    status: STATUS_VALUES.has(status) ? (status as AssessmentStatus) : "",
    sortBy: SORT_FIELD_VALUES.has(sortBy)
      ? (sortBy as AssessmentSortField)
      : DEFAULT_ASSESSMENT_FILTERS.sortBy,
    order: SORT_ORDER_VALUES.has(order)
      ? (order as SortOrder)
      : DEFAULT_ASSESSMENT_FILTERS.order,
    page: parsePositiveInt(readParam(source, "page"), 1),
    limit: parsePositiveInt(readParam(source, "limit"), 10, 1, 100),
  };
}

export function assessmentFiltersToSearchParams(
  filters: AssessmentListFilters
): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.search) {
    params.set("search", filters.search);
  }
  if (filters.status) {
    params.set("status", filters.status);
  }
  if (filters.sortBy !== DEFAULT_ASSESSMENT_FILTERS.sortBy) {
    params.set("sortBy", filters.sortBy);
  }
  if (filters.order !== DEFAULT_ASSESSMENT_FILTERS.order) {
    params.set("order", filters.order);
  }
  if (filters.page !== DEFAULT_ASSESSMENT_FILTERS.page) {
    params.set("page", String(filters.page));
  }
  if (filters.limit !== DEFAULT_ASSESSMENT_FILTERS.limit) {
    params.set("limit", String(filters.limit));
  }
  return params;
}

export function buildAssessmentListPath(
  filters: AssessmentListFilters
): string {
  const query = assessmentFiltersToSearchParams(filters).toString();
  return query ? `/assessments?${query}` : "/assessments";
}

export function hasActiveAssessmentFilters(
  filters: AssessmentListFilters
): boolean {
  return Boolean(filters.search || filters.status);
}
