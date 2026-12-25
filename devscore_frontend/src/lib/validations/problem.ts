import { z } from "zod";

import {
  MAX_CONSTRAINTS_LENGTH,
  MAX_MCQ_OPTIONS,
  MAX_MEMORY_LIMIT_MB,
  MAX_OPTION_TEXT_LENGTH,
  MAX_POINTS,
  MAX_PROBLEM_TAGS,
  MAX_STARTER_CODE_LENGTH,
  MAX_STATEMENT_LENGTH,
  MAX_TAG_LENGTH,
  MAX_TEST_CASES,
  MAX_TEST_INPUT_LENGTH,
  MAX_TEST_OUTPUT_LENGTH,
  MAX_TIME_LIMIT_MS,
  MAX_TITLE_LENGTH,
  MAX_WEIGHT,
  MIN_MCQ_OPTIONS,
  MIN_MEMORY_LIMIT_MB,
  MIN_POINTS,
  MIN_TIME_LIMIT_MS,
  MIN_WEIGHT,
  type LanguageCode,
  type ProblemCreatePayload,
} from "@/types/problem";

export interface ProblemOptionFormValue {
  text: string;
  is_correct: boolean;
}

export interface ProblemTestCaseFormValue {
  input: string;
  expected_output: string;
  is_sample: boolean;
  weight: string;
}

const problemFormBaseSchema = z.object({
  type: z.enum(["coding", "mcq", "written"], {
    message: "Choose a valid problem type.",
  }),
  title: z.string(),
  statement: z.string(),
  constraints: z.string(),
  difficulty: z.enum(["easy", "medium", "hard"], {
    message: "Choose a valid difficulty.",
  }),
  points: z.string(),
  tags: z.array(z.string()),
  allowed_languages: z.array(
    z.enum(["python", "javascript", "java", "cpp"], {
      message: "Choose a valid language.",
    })
  ),
  starter_code: z.record(z.string(), z.string()),
  time_limit_ms: z.string(),
  memory_limit_mb: z.string(),
  allow_multiple_answers: z.boolean(),
  options: z.array(
    z.object({
      text: z.string(),
      is_correct: z.boolean(),
    })
  ),
  test_cases: z.array(
    z.object({
      input: z.string(),
      expected_output: z.string(),
      is_sample: z.boolean(),
      weight: z.string(),
    })
  ),
});

export type ProblemFormValues = z.infer<typeof problemFormBaseSchema>;

function parseWholeNumber(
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

function normalizeTagName(value: string): string {
  return value.trim().replace(/\s+/g, " ");
}

export const problemFormSchema = problemFormBaseSchema.superRefine(
  (values, ctx) => {
    const addIssue = (field: string, message: string) => {
      ctx.addIssue({
        code: "custom",
        path: [field],
        message,
      });
    };

    const title = values.title.trim();
    if (!title) {
      addIssue("title", "Title is required.");
    } else if (title.length > MAX_TITLE_LENGTH) {
      addIssue(
        "title",
        `Title must be ${MAX_TITLE_LENGTH} characters or fewer.`
      );
    }

    if (!values.statement.trim()) {
      addIssue("statement", "Statement is required.");
    } else if (values.statement.length > MAX_STATEMENT_LENGTH) {
      addIssue(
        "statement",
        `Statement must be ${MAX_STATEMENT_LENGTH.toLocaleString("en-US")} characters or fewer.`
      );
    }

    if (
      parseWholeNumber(values.points, MIN_POINTS, MAX_POINTS) === null
    ) {
      addIssue(
        "points",
        `Points must be a whole number between ${MIN_POINTS} and ${MAX_POINTS}.`
      );
    }

    if (values.tags.length > MAX_PROBLEM_TAGS) {
      addIssue("tags", `You can add up to ${MAX_PROBLEM_TAGS} tags.`);
    } else {
      let tagError: string | null = null;
      for (const rawTag of values.tags) {
        const name = normalizeTagName(rawTag);
        if (!name) {
          tagError = "Tag names cannot be blank.";
          break;
        }
        if (name.length > MAX_TAG_LENGTH) {
          tagError = `Tag names cannot exceed ${MAX_TAG_LENGTH} characters.`;
          break;
        }
      }
      if (tagError) {
        addIssue("tags", tagError);
      }
    }

    if (values.type === "coding") {
      if (values.constraints.length > MAX_CONSTRAINTS_LENGTH) {
        addIssue(
          "constraints",
          `Constraints must be ${MAX_CONSTRAINTS_LENGTH.toLocaleString("en-US")} characters or fewer.`
        );
      }

      if (values.allowed_languages.length === 0) {
        addIssue(
          "allowed_languages",
          "Select at least one allowed language."
        );
      }

      const allowedLanguages = new Set<string>(values.allowed_languages);
      let starterCodeError: string | null = null;
      for (const [language, code] of Object.entries(values.starter_code)) {
        if (!allowedLanguages.has(language)) {
          starterCodeError =
            "Starter code is only allowed for selected languages.";
          break;
        }
        if (code.length > MAX_STARTER_CODE_LENGTH) {
          starterCodeError = `Starter code entries must be ${MAX_STARTER_CODE_LENGTH.toLocaleString("en-US")} characters or fewer.`;
          break;
        }
      }
      if (starterCodeError) {
        addIssue("starter_code", starterCodeError);
      }

      if (
        parseWholeNumber(
          values.time_limit_ms,
          MIN_TIME_LIMIT_MS,
          MAX_TIME_LIMIT_MS
        ) === null
      ) {
        addIssue(
          "time_limit_ms",
          `Time limit must be a whole number between ${MIN_TIME_LIMIT_MS} and ${MAX_TIME_LIMIT_MS} ms.`
        );
      }

      if (
        parseWholeNumber(
          values.memory_limit_mb,
          MIN_MEMORY_LIMIT_MB,
          MAX_MEMORY_LIMIT_MB
        ) === null
      ) {
        addIssue(
          "memory_limit_mb",
          `Memory limit must be a whole number between ${MIN_MEMORY_LIMIT_MB} and ${MAX_MEMORY_LIMIT_MB} MB.`
        );
      }

      if (values.test_cases.length > MAX_TEST_CASES) {
        addIssue(
          "test_cases",
          `A problem can have at most ${MAX_TEST_CASES} test cases.`
        );
      } else {
        let testCaseError: string | null = null;
        for (let index = 0; index < values.test_cases.length; index += 1) {
          const testCase = values.test_cases[index];
          const prefix = `Test case ${index + 1}: `;
          if (testCase.input.length > MAX_TEST_INPUT_LENGTH) {
            testCaseError = `${prefix}input must be ${MAX_TEST_INPUT_LENGTH.toLocaleString("en-US")} characters or fewer.`;
            break;
          }
          if (!testCase.expected_output.trim()) {
            testCaseError = `${prefix}expected output is required.`;
            break;
          }
          if (testCase.expected_output.length > MAX_TEST_OUTPUT_LENGTH) {
            testCaseError = `${prefix}expected output must be ${MAX_TEST_OUTPUT_LENGTH.toLocaleString("en-US")} characters or fewer.`;
            break;
          }
          if (
            parseWholeNumber(testCase.weight, MIN_WEIGHT, MAX_WEIGHT) === null
          ) {
            testCaseError = `${prefix}weight must be a whole number between ${MIN_WEIGHT} and ${MAX_WEIGHT}.`;
            break;
          }
        }
        if (testCaseError) {
          addIssue("test_cases", testCaseError);
        }
      }
    } else if (values.type === "mcq") {
      if (
        values.options.length < MIN_MCQ_OPTIONS ||
        values.options.length > MAX_MCQ_OPTIONS
      ) {
        addIssue(
          "options",
          `Provide between ${MIN_MCQ_OPTIONS} and ${MAX_MCQ_OPTIONS} options.`
        );
      } else {
        let optionError: string | null = null;
        for (let index = 0; index < values.options.length; index += 1) {
          const option = values.options[index];
          const prefix = `Option ${index + 1}: `;
          if (!option.text.trim()) {
            optionError = `${prefix}text is required.`;
            break;
          }
          if (option.text.length > MAX_OPTION_TEXT_LENGTH) {
            optionError = `${prefix}text must be ${MAX_OPTION_TEXT_LENGTH.toLocaleString("en-US")} characters or fewer.`;
            break;
          }
        }

        if (!optionError) {
          const correctCount = values.options.filter(
            (option) => option.is_correct
          ).length;
          if (values.allow_multiple_answers) {
            if (correctCount < 1) {
              optionError = "Select at least one correct answer.";
            }
          } else if (correctCount !== 1) {
            optionError =
              "Single-answer questions must have exactly one correct option.";
          }
        }

        if (optionError) {
          addIssue("options", optionError);
        }
      }
    }
  }
);

export function normalizeProblemTag(value: string): string {
  return normalizeTagName(value);
}

export function dedupeProblemTags(tags: string[]): string[] {
  const resolved: string[] = [];
  const seen = new Set<string>();
  for (const rawTag of tags) {
    const name = normalizeTagName(rawTag);
    if (!name) {
      continue;
    }
    const key = name.toLowerCase();
    if (seen.has(key)) {
      continue;
    }
    seen.add(key);
    resolved.push(name);
  }
  return resolved;
}

export function buildProblemPayload(
  values: ProblemFormValues
): ProblemCreatePayload {
  const payload: ProblemCreatePayload = {
    type: values.type,
    title: values.title.trim(),
    statement: values.statement,
    difficulty: values.difficulty,
    points: Number(values.points.trim()),
    tags: dedupeProblemTags(values.tags),
  };

  if (values.type === "coding") {
    const allowedLanguages = [...values.allowed_languages];
    const starterCode: Record<string, string> = {};
    for (const language of allowedLanguages) {
      starterCode[language] = values.starter_code[language] ?? "";
    }
    payload.constraints = values.constraints;
    payload.allowed_languages = allowedLanguages as LanguageCode[];
    payload.starter_code = starterCode;
    payload.time_limit_ms = Number(values.time_limit_ms.trim());
    payload.memory_limit_mb = Number(values.memory_limit_mb.trim());
    payload.test_cases = values.test_cases.map((testCase) => ({
      input: testCase.input,
      expected_output: testCase.expected_output,
      is_sample: testCase.is_sample,
      weight: Number(testCase.weight.trim()),
    }));
  } else if (values.type === "mcq") {
    payload.allow_multiple_answers = values.allow_multiple_answers;
    payload.options = values.options.map((option) => ({
      text: option.text.trim(),
      is_correct: option.is_correct,
    }));
  }

  return payload;
}
