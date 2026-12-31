import { z } from "zod";

import {
  MAX_ASSESSMENT_DURATION_MINUTES,
  MAX_ASSESSMENT_INSTRUCTIONS_LENGTH,
  MAX_ASSESSMENT_PASS_MARK,
  MAX_ASSESSMENT_QUESTIONS,
  MAX_ASSESSMENT_QUESTION_POINTS,
  MAX_ASSESSMENT_TITLE_LENGTH,
  MIN_ASSESSMENT_DURATION_MINUTES,
  MIN_ASSESSMENT_PASS_MARK,
  MIN_ASSESSMENT_QUESTION_POINTS,
} from "@/types/assessment";
import type { ProblemType } from "@/types/problem";

export interface AssessmentDetailsValues {
  title: string;
  instructions: string;
  duration_minutes: string;
}

export interface AssessmentScoringValues {
  pass_mark: string;
  shuffle_questions: boolean;
  shuffle_options: boolean;
}

export function parseWholeNumberInput(
  value: string,
  min: number,
  max: number
): number | null {
  const trimmed = value.trim();
  if (!/^\d+$/.test(trimmed)) {
    return null;
  }
  const parsed = Number(trimmed);
  if (!Number.isSafeInteger(parsed) || parsed < min || parsed > max) {
    return null;
  }
  return parsed;
}

function issuesToFieldErrors(
  issues: ReadonlyArray<{ path: PropertyKey[]; message: string }>
): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const issue of issues) {
    const key = issue.path.map(String).join(".") || "form";
    if (!errors[key]) {
      errors[key] = issue.message;
    }
  }
  return errors;
}

export const assessmentDetailsSchema = z
  .object({
    title: z.string(),
    instructions: z.string(),
    duration_minutes: z.string(),
  })
  .superRefine((values, ctx) => {
    const title = values.title.trim();
    if (!title) {
      ctx.addIssue({
        code: "custom",
        path: ["title"],
        message: "Title is required.",
      });
    } else if (title.length > MAX_ASSESSMENT_TITLE_LENGTH) {
      ctx.addIssue({
        code: "custom",
        path: ["title"],
        message: `Title must be ${MAX_ASSESSMENT_TITLE_LENGTH} characters or fewer.`,
      });
    }

    if (values.instructions.length > MAX_ASSESSMENT_INSTRUCTIONS_LENGTH) {
      ctx.addIssue({
        code: "custom",
        path: ["instructions"],
        message: `Instructions must be ${MAX_ASSESSMENT_INSTRUCTIONS_LENGTH.toLocaleString("en-US")} characters or fewer.`,
      });
    }

    if (
      parseWholeNumberInput(
        values.duration_minutes,
        MIN_ASSESSMENT_DURATION_MINUTES,
        MAX_ASSESSMENT_DURATION_MINUTES
      ) === null
    ) {
      ctx.addIssue({
        code: "custom",
        path: ["duration_minutes"],
        message: `Duration must be a whole number between ${MIN_ASSESSMENT_DURATION_MINUTES} and ${MAX_ASSESSMENT_DURATION_MINUTES} minutes.`,
      });
    }
  });

export const assessmentScoringSchema = z
  .object({
    pass_mark: z.string(),
    shuffle_questions: z.boolean(),
    shuffle_options: z.boolean(),
  })
  .superRefine((values, ctx) => {
    if (
      parseWholeNumberInput(
        values.pass_mark,
        MIN_ASSESSMENT_PASS_MARK,
        MAX_ASSESSMENT_PASS_MARK
      ) === null
    ) {
      ctx.addIssue({
        code: "custom",
        path: ["pass_mark"],
        message: `Pass mark must be a whole number between ${MIN_ASSESSMENT_PASS_MARK} and ${MAX_ASSESSMENT_PASS_MARK.toLocaleString("en-US")}.`,
      });
    }
  });

const questionSelectionEntrySchema = z.object({
  problem_id: z.string().min(1, "Problem is required."),
  points: z.string(),
});

export const assessmentQuestionsSchema = z
  .object({
    questions: z.array(questionSelectionEntrySchema),
  })
  .superRefine((values, ctx) => {
    if (values.questions.length > MAX_ASSESSMENT_QUESTIONS) {
      ctx.addIssue({
        code: "custom",
        path: ["questions"],
        message: `An assessment can include at most ${MAX_ASSESSMENT_QUESTIONS} questions.`,
      });
    }

    const seen = new Map<string, number>();
    values.questions.forEach((question, index) => {
      if (seen.has(question.problem_id)) {
        ctx.addIssue({
          code: "custom",
          path: ["questions", index, "problem_id"],
          message: "This problem is already included in the assessment.",
        });
      } else {
        seen.set(question.problem_id, index);
      }
      if (
        parseWholeNumberInput(
          question.points,
          MIN_ASSESSMENT_QUESTION_POINTS,
          MAX_ASSESSMENT_QUESTION_POINTS
        ) === null
      ) {
        ctx.addIssue({
          code: "custom",
          path: ["questions", index, "points"],
          message: `Points must be a whole number between ${MIN_ASSESSMENT_QUESTION_POINTS} and ${MAX_ASSESSMENT_QUESTION_POINTS}.`,
        });
      }
    });
  });

export function validateAssessmentDetails(
  values: AssessmentDetailsValues
): Record<string, string> {
  const result = assessmentDetailsSchema.safeParse(values);
  if (result.success) {
    return {};
  }
  return issuesToFieldErrors(result.error.issues);
}

export function validateAssessmentScoring(
  values: AssessmentScoringValues
): Record<string, string> {
  const result = assessmentScoringSchema.safeParse(values);
  if (result.success) {
    return {};
  }
  return issuesToFieldErrors(result.error.issues);
}

export interface AssessmentQuestionValidationResult {
  general: string[];
  byProblemId: Record<string, string>;
  hasErrors: boolean;
}

export function validateAssessmentQuestions(
  questions: ReadonlyArray<{ problem_id: string; points: string }>
): AssessmentQuestionValidationResult {
  const result = assessmentQuestionsSchema.safeParse({
    questions: questions.map((question) => ({
      problem_id: question.problem_id,
      points: question.points,
    })),
  });
  if (result.success) {
    return { general: [], byProblemId: {}, hasErrors: false };
  }

  const general: string[] = [];
  const byProblemId: Record<string, string> = {};
  for (const issue of result.error.issues) {
    const [root, indexPart] = issue.path;
    if (root === "questions" && typeof indexPart === "number") {
      const question = questions[indexPart];
      const key = question?.problem_id ?? `index-${indexPart}`;
      if (!byProblemId[key]) {
        byProblemId[key] = issue.message;
      }
    } else if (!general.includes(issue.message)) {
      general.push(issue.message);
    }
  }

  return {
    general,
    byProblemId,
    hasErrors: general.length > 0 || Object.keys(byProblemId).length > 0,
  };
}

export interface AssessmentPublishQuestion {
  title?: string;
  type?: ProblemType;
  points: number;
  sample_test_case_count?: number;
  hidden_test_case_count?: number;
}

export interface AssessmentPublishInput {
  title?: string;
  duration_minutes: number;
  pass_mark: number;
  questions: ReadonlyArray<AssessmentPublishQuestion>;
}

/**
 * Mirror the server-side publish rules so recruiters see concrete issues
 * before saving or attempting to publish.
 */
export function getAssessmentPublishIssues(
  input: AssessmentPublishInput
): string[] {
  const issues: string[] = [];

  if (input.title !== undefined && !input.title.trim()) {
    issues.push("Assessment title is required.");
  }

  if (
    !Number.isFinite(input.duration_minutes) ||
    input.duration_minutes <= 0
  ) {
    issues.push("Duration must be greater than 0 minutes.");
  }

  if (input.questions.length === 0) {
    issues.push("Add at least one question before publishing.");
  }

  const totalPoints = input.questions.reduce(
    (sum, question) =>
      Number.isFinite(question.points) ? sum + question.points : sum,
    0
  );

  if (!Number.isFinite(input.pass_mark) || input.pass_mark <= 0) {
    issues.push("Pass mark must be greater than 0.");
  } else if (input.questions.length > 0 && input.pass_mark > totalPoints) {
    issues.push(
      `Pass mark cannot exceed the total score (${totalPoints}).`
    );
  }

  input.questions.forEach((question, index) => {
    const label = `Question ${index + 1}${question.title ? ` (${question.title})` : ""}`;
    if (
      !Number.isInteger(question.points) ||
      question.points < MIN_ASSESSMENT_QUESTION_POINTS ||
      question.points > MAX_ASSESSMENT_QUESTION_POINTS
    ) {
      issues.push(
        `${label}: Points must be between ${MIN_ASSESSMENT_QUESTION_POINTS} and ${MAX_ASSESSMENT_QUESTION_POINTS}.`
      );
    }
    if (question.type === "coding") {
      const hasSample = (question.sample_test_case_count ?? 0) > 0;
      const hasHidden = (question.hidden_test_case_count ?? 0) > 0;
      if (!hasSample || !hasHidden) {
        issues.push(
          `${label}: Coding problems need at least one sample and one hidden test case.`
        );
      }
    }
  });

  return issues;
}
