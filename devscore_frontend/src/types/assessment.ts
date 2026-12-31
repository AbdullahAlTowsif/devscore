import type {
  Difficulty,
  LanguageCode,
  MCQOption,
  ProblemType,
  SortOrder,
  Tag,
} from "@/types/problem";

export type { SortOrder };

export const ASSESSMENT_STATUSES = [
  { value: "draft", label: "Draft" },
  { value: "published", label: "Published" },
  { value: "closed", label: "Closed" },
  { value: "archived", label: "Archived" },
] as const;

export type AssessmentStatus = (typeof ASSESSMENT_STATUSES)[number]["value"];

export const ASSESSMENT_SORT_FIELDS = [
  { value: "createdAt", label: "Date created" },
  { value: "updatedAt", label: "Last updated" },
  { value: "title", label: "Title" },
  { value: "durationMinutes", label: "Duration" },
  { value: "passMark", label: "Pass mark" },
] as const;

export type AssessmentSortField =
  (typeof ASSESSMENT_SORT_FIELDS)[number]["value"];

export const ASSESSMENT_QUESTION_SOURCES = ["live", "snapshot"] as const;

export type AssessmentQuestionSource =
  (typeof ASSESSMENT_QUESTION_SOURCES)[number];

export const MAX_ASSESSMENT_TITLE_LENGTH = 200;
export const MAX_ASSESSMENT_INSTRUCTIONS_LENGTH = 10000;
export const MIN_ASSESSMENT_DURATION_MINUTES = 1;
export const MAX_ASSESSMENT_DURATION_MINUTES = 1440;
export const DEFAULT_ASSESSMENT_DURATION_MINUTES = 60;
export const MIN_ASSESSMENT_PASS_MARK = 0;
export const MAX_ASSESSMENT_PASS_MARK = 1_000_000;
export const DEFAULT_ASSESSMENT_PASS_MARK = 0;
export const MIN_ASSESSMENT_QUESTION_POINTS = 1;
export const MAX_ASSESSMENT_QUESTION_POINTS = 1000;
export const MAX_ASSESSMENT_QUESTIONS = 100;

export interface AssessmentProblemTestCase {
  input: string;
  expected_output: string;
  is_sample: boolean;
  weight: number;
}

export interface AssessmentProblemContent {
  id: string;
  title: string;
  type: ProblemType;
  statement: string;
  constraints: string;
  difficulty: Difficulty;
  points: number;
  allowed_languages: LanguageCode[];
  starter_code: Record<string, string>;
  time_limit_ms: number;
  memory_limit_mb: number;
  allow_multiple_answers: boolean;
  tags: Tag[];
  options: MCQOption[];
  test_cases: AssessmentProblemTestCase[];
  images: Array<{ url: string }>;
  option_count: number;
  test_case_count: number;
  sample_test_case_count: number;
  hidden_test_case_count: number;
}

export interface AssessmentQuestionItem {
  id: string;
  problem_id: string;
  order: number;
  points: number;
  source: AssessmentQuestionSource;
  problem: AssessmentProblemContent;
}

export interface AssessmentListItem {
  id: string;
  title: string;
  status: AssessmentStatus;
  duration_minutes: number;
  pass_mark: number;
  shuffle_questions: boolean;
  shuffle_options: boolean;
  question_count: number;
  total_points: number;
  published_at: string | null;
  closed_at: string | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AssessmentDetail extends AssessmentListItem {
  instructions: string;
  questions: AssessmentQuestionItem[];
}

export interface AssessmentQuestionDraft {
  problem_id: string;
  title: string;
  type: ProblemType;
  difficulty: Difficulty;
  problem_points: number;
  points: string;
  sample_test_case_count: number;
  hidden_test_case_count: number;
  option_count: number;
  source?: AssessmentQuestionSource;
  problem?: AssessmentProblemContent;
}

export interface AssessmentCreatePayload {
  title: string;
  instructions?: string;
  duration_minutes?: number;
  pass_mark?: number;
  shuffle_questions?: boolean;
  shuffle_options?: boolean;
}

export type AssessmentUpdatePayload = Partial<AssessmentCreatePayload>;

export interface AssessmentQuestionInput {
  problem_id: string;
  points?: number;
}

export interface AssessmentQuestionsPutPayload {
  questions: AssessmentQuestionInput[];
}

export interface AssessmentListFilters {
  search: string;
  status: AssessmentStatus | "";
  sortBy: AssessmentSortField;
  order: SortOrder;
  page: number;
  limit: number;
}
