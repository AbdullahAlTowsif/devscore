export const PROBLEM_TYPES = [
  { value: "coding", label: "Coding" },
  { value: "mcq", label: "Multiple choice" },
  { value: "written", label: "Written" },
] as const;

export type ProblemType = (typeof PROBLEM_TYPES)[number]["value"];

export const DIFFICULTIES = [
  { value: "easy", label: "Easy" },
  { value: "medium", label: "Medium" },
  { value: "hard", label: "Hard" },
] as const;

export type Difficulty = (typeof DIFFICULTIES)[number]["value"];

export const LANGUAGES = [
  { value: "python", label: "Python" },
  { value: "javascript", label: "JavaScript" },
  { value: "java", label: "Java" },
  { value: "cpp", label: "C++" },
] as const;

export type LanguageCode = (typeof LANGUAGES)[number]["value"];

export const PROBLEM_SORT_FIELDS = [
  { value: "createdAt", label: "Date created" },
  { value: "updatedAt", label: "Last updated" },
  { value: "title", label: "Title" },
  { value: "points", label: "Points" },
] as const;

export type ProblemSortField = (typeof PROBLEM_SORT_FIELDS)[number]["value"];

export const SORT_ORDERS = [
  { value: "desc", label: "Descending" },
  { value: "asc", label: "Ascending" },
] as const;

export type SortOrder = (typeof SORT_ORDERS)[number]["value"];

export const MAX_TITLE_LENGTH = 200;
export const MAX_STATEMENT_LENGTH = 10000;
export const MAX_CONSTRAINTS_LENGTH = 5000;
export const MIN_POINTS = 1;
export const MAX_POINTS = 1000;
export const MAX_PROBLEM_TAGS = 20;
export const MAX_TAG_LENGTH = 50;
export const MIN_MCQ_OPTIONS = 2;
export const MAX_MCQ_OPTIONS = 10;
export const MAX_OPTION_TEXT_LENGTH = 1000;
export const MAX_TEST_CASES = 50;
export const MAX_TEST_INPUT_LENGTH = 5000;
export const MAX_TEST_OUTPUT_LENGTH = 5000;
export const MIN_WEIGHT = 1;
export const MAX_WEIGHT = 100;
export const MAX_STARTER_CODE_LENGTH = 10000;
export const MIN_TIME_LIMIT_MS = 100;
export const MAX_TIME_LIMIT_MS = 10000;
export const DEFAULT_TIME_LIMIT_MS = 2000;
export const MIN_MEMORY_LIMIT_MB = 16;
export const MAX_MEMORY_LIMIT_MB = 512;
export const DEFAULT_MEMORY_LIMIT_MB = 256;
export const MAX_STATEMENT_IMAGES = 5;

export interface Tag {
  id: string;
  name: string;
}

export interface StatementImage {
  url: string;
}

export interface MCQOption {
  id: string;
  text: string;
  is_correct: boolean;
  order: number;
}

export interface TestCase {
  id: string;
  input: string;
  expected_output: string;
  is_sample: boolean;
  weight: number;
}

export interface ProblemListItem {
  id: string;
  title: string;
  type: ProblemType;
  difficulty: Difficulty;
  points: number;
  tags: Tag[];
  option_count: number;
  test_case_count: number;
  sample_test_case_count: number;
  hidden_test_case_count: number;
  created_at: string;
  updated_at: string;
}

export interface Problem extends ProblemListItem {
  statement: string;
  constraints: string;
  allowed_languages: LanguageCode[];
  starter_code: Record<string, string>;
  time_limit_ms: number;
  memory_limit_mb: number;
  allow_multiple_answers: boolean;
  options: MCQOption[];
  test_cases: TestCase[];
  images: StatementImage[];
}

export interface ProblemOptionInput {
  text: string;
  is_correct: boolean;
}

export interface ProblemTestCaseInput {
  input: string;
  expected_output: string;
  is_sample: boolean;
  weight: number;
}

export interface ProblemCreatePayload {
  type: ProblemType;
  title: string;
  statement: string;
  difficulty: Difficulty;
  points: number;
  tags?: string[];
  constraints?: string;
  allowed_languages?: LanguageCode[];
  starter_code?: Record<string, string>;
  time_limit_ms?: number;
  memory_limit_mb?: number;
  allow_multiple_answers?: boolean;
  options?: ProblemOptionInput[];
  test_cases?: ProblemTestCaseInput[];
  image_upload_ids?: string[];
}

export type ProblemUpdatePayload = Partial<ProblemCreatePayload>;

export interface ProblemListFilters {
  search: string;
  type: ProblemType | "";
  difficulty: Difficulty | "";
  tag: string;
  sortBy: ProblemSortField;
  order: SortOrder;
  page: number;
  limit: number;
}
