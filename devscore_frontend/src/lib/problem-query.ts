import {
  DIFFICULTIES,
  PROBLEM_SORT_FIELDS,
  PROBLEM_TYPES,
  SORT_ORDERS,
  type Difficulty,
  type ProblemListFilters,
  type ProblemSortField,
  type ProblemType,
  type SortOrder,
} from "@/types/problem";

export const DEFAULT_PROBLEM_FILTERS: ProblemListFilters = {
  search: "",
  type: "",
  difficulty: "",
  tag: "",
  sortBy: "createdAt",
  order: "desc",
  page: 1,
  limit: 10,
};

type SearchParamsSource =
  | URLSearchParams
  | Record<string, string | string[] | undefined>;

const PROBLEM_TYPE_VALUES = new Set<string>(
  PROBLEM_TYPES.map((item) => item.value)
);
const DIFFICULTY_VALUES = new Set<string>(
  DIFFICULTIES.map((item) => item.value)
);
const SORT_FIELD_VALUES = new Set<string>(
  PROBLEM_SORT_FIELDS.map((item) => item.value)
);
const SORT_ORDER_VALUES = new Set<string>(
  SORT_ORDERS.map((item) => item.value)
);
const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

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

export function parseProblemListFilters(
  source: SearchParamsSource
): ProblemListFilters {
  const search = (readParam(source, "search") ?? "").trim().slice(0, 200);
  const type = readParam(source, "type") ?? "";
  const difficulty = readParam(source, "difficulty") ?? "";
  const tag = (readParam(source, "tag") ?? "").trim();
  const sortBy = readParam(source, "sortBy") ?? "";
  const order = readParam(source, "order") ?? "";

  return {
    search,
    type: PROBLEM_TYPE_VALUES.has(type) ? (type as ProblemType) : "",
    difficulty: DIFFICULTY_VALUES.has(difficulty)
      ? (difficulty as Difficulty)
      : "",
    tag: UUID_PATTERN.test(tag) ? tag : "",
    sortBy: SORT_FIELD_VALUES.has(sortBy)
      ? (sortBy as ProblemSortField)
      : DEFAULT_PROBLEM_FILTERS.sortBy,
    order: SORT_ORDER_VALUES.has(order)
      ? (order as SortOrder)
      : DEFAULT_PROBLEM_FILTERS.order,
    page: parsePositiveInt(readParam(source, "page"), 1),
    limit: parsePositiveInt(readParam(source, "limit"), 10, 1, 100),
  };
}

export function problemFiltersToSearchParams(
  filters: ProblemListFilters
): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.search) {
    params.set("search", filters.search);
  }
  if (filters.type) {
    params.set("type", filters.type);
  }
  if (filters.difficulty) {
    params.set("difficulty", filters.difficulty);
  }
  if (filters.tag) {
    params.set("tag", filters.tag);
  }
  if (filters.sortBy !== DEFAULT_PROBLEM_FILTERS.sortBy) {
    params.set("sortBy", filters.sortBy);
  }
  if (filters.order !== DEFAULT_PROBLEM_FILTERS.order) {
    params.set("order", filters.order);
  }
  if (filters.page !== DEFAULT_PROBLEM_FILTERS.page) {
    params.set("page", String(filters.page));
  }
  if (filters.limit !== DEFAULT_PROBLEM_FILTERS.limit) {
    params.set("limit", String(filters.limit));
  }
  return params;
}

export function buildProblemListPath(filters: ProblemListFilters): string {
  const query = problemFiltersToSearchParams(filters).toString();
  return query ? `/problems?${query}` : "/problems";
}

export function hasActiveProblemFilters(filters: ProblemListFilters): boolean {
  return Boolean(
    filters.search || filters.type || filters.difficulty || filters.tag
  );
}
