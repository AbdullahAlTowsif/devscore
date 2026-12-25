"use client";

import { useForm } from "@tanstack/react-form";
import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { McqOptionsEditor } from "@/components/modules/problems/mcq-options-editor";
import {
  StatementImagesEditor,
  type ImageUploadSlot,
} from "@/components/modules/problems/statement-images-editor";
import { TestCasesEditor } from "@/components/modules/problems/test-cases-editor";
import { TagInput } from "@/components/shared/tag-input";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { apiClient } from "@/lib/apiClient";
import { ApiError, firstValidationError, mapApiErrors } from "@/lib/errors";
import {
  buildProblemPayload,
  problemFormSchema,
  type ProblemFormValues,
} from "@/lib/validations/problem";
import {
  DEFAULT_MEMORY_LIMIT_MB,
  DEFAULT_TIME_LIMIT_MS,
  DIFFICULTIES,
  LANGUAGES,
  MAX_CONSTRAINTS_LENGTH,
  MAX_MEMORY_LIMIT_MB,
  MAX_POINTS,
  MAX_PROBLEM_TAGS,
  MAX_STARTER_CODE_LENGTH,
  MAX_STATEMENT_IMAGES,
  MAX_STATEMENT_LENGTH,
  MAX_TAG_LENGTH,
  MAX_TIME_LIMIT_MS,
  MAX_TITLE_LENGTH,
  MIN_MEMORY_LIMIT_MB,
  MIN_POINTS,
  MIN_TIME_LIMIT_MS,
  PROBLEM_TYPES,
  type LanguageCode,
  type Problem,
  type ProblemType,
  type Tag,
} from "@/types/problem";

interface ProblemFormProps {
  initialProblem: Problem | null;
  tags: Tag[];
  disabled?: boolean;
}

function toFormValues(problem: Problem | null): ProblemFormValues {
  if (!problem) {
    return {
      type: "coding",
      title: "",
      statement: "",
      constraints: "",
      difficulty: "medium",
      points: "100",
      tags: [],
      allowed_languages: ["python"],
      starter_code: { python: "" },
      time_limit_ms: String(DEFAULT_TIME_LIMIT_MS),
      memory_limit_mb: String(DEFAULT_MEMORY_LIMIT_MB),
      allow_multiple_answers: false,
      options: [
        { text: "", is_correct: false },
        { text: "", is_correct: false },
      ],
      test_cases: [],
    };
  }

  const starterCode: Record<string, string> = {};
  for (const language of problem.allowed_languages) {
    starterCode[language] = problem.starter_code?.[language] ?? "";
  }

  return {
    type: problem.type,
    title: problem.title,
    statement: problem.statement,
    constraints: problem.constraints ?? "",
    difficulty: problem.difficulty,
    points: String(problem.points),
    tags: problem.tags.map((tag) => tag.name),
    allowed_languages: [...problem.allowed_languages],
    starter_code: starterCode,
    time_limit_ms: String(problem.time_limit_ms),
    memory_limit_mb: String(problem.memory_limit_mb),
    allow_multiple_answers: problem.allow_multiple_answers,
    options: [...problem.options]
      .sort((first, second) => first.order - second.order)
      .map((option) => ({
        text: option.text,
        is_correct: option.is_correct,
      })),
    test_cases: problem.test_cases.map((testCase) => ({
      input: testCase.input ?? "",
      expected_output: testCase.expected_output,
      is_sample: testCase.is_sample,
      weight: String(testCase.weight),
    })),
  };
}

export function ProblemForm({
  initialProblem,
  tags,
  disabled = false,
}: ProblemFormProps) {
  const isEdit = initialProblem !== null;
  const router = useRouter();
  const queryClient = useQueryClient();

  const [currentImages, setCurrentImages] = useState(
    initialProblem?.images ?? []
  );
  const [imageSlots, setImageSlots] = useState<ImageUploadSlot[]>([]);
  const [clearExistingImages, setClearExistingImages] = useState(false);
  const [imageError, setImageError] = useState<string | null>(null);
  const nextSlotKeyRef = useRef(0);
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({});
  const [saved, setSaved] = useState(false);

  const form = useForm({
    defaultValues: toFormValues(initialProblem),
    validators: {
      onChange: problemFormSchema,
      onSubmit: problemFormSchema,
    },
    onSubmit: async ({ value }) => {
      setSaved(false);
      setServerErrors({});
      setImageError(null);

      const pendingSlots = imageSlots.filter((slot) => !slot.uploadId);
      if (pendingSlots.length > 0) {
        setImageError(
          "Wait for all image uploads to finish or remove empty image slots before saving."
        );
        return;
      }

      const completedUploadIds = imageSlots
        .map((slot) => slot.uploadId)
        .filter((uploadId): uploadId is string => uploadId !== null);

      const payload: Record<string, unknown> = {
        ...buildProblemPayload(value),
      };
      if (isEdit) {
        delete payload.type;
      }
      if (completedUploadIds.length > 0) {
        payload.image_upload_ids = completedUploadIds;
      } else if (clearExistingImages) {
        payload.image_upload_ids = [];
      }

      try {
        if (isEdit && initialProblem) {
          const updated = await apiClient<Problem>(
            `/problems/${initialProblem.id}`,
            {
              method: "PATCH",
              body: JSON.stringify(payload),
            }
          );
          setCurrentImages(updated.images);
          setImageSlots([]);
          setClearExistingImages(false);
          setImageError(null);
          setServerErrors({});
          form.reset(toFormValues(updated));
          setSaved(true);
          toast.success("Problem updated.");
          await queryClient.invalidateQueries({ queryKey: ["problems"] });
        } else {
          await apiClient<Problem>("/problems", {
            method: "POST",
            body: JSON.stringify(payload),
          });
          toast.success("Problem created.");
          await queryClient.invalidateQueries({ queryKey: ["problems"] });
          router.push("/recruiter/problems");
          router.refresh();
        }
      } catch (error) {
        if (error instanceof ApiError) {
          const mapped = mapApiErrors(error);
          setServerErrors(mapped);
          if (mapped.image_upload_ids) {
            setImageError(mapped.image_upload_ids);
          }
          toast.error(
            error.message === "Validation failed"
              ? "Please fix the highlighted fields."
              : error.message
          );
        } else {
          toast.error(
            isEdit
              ? "Could not update the problem. Please try again."
              : "Could not create the problem. Please try again."
          );
        }
      }
    },
  });

  function clearServerError(name: string) {
    setServerErrors((previous) => {
      if (!previous[name]) {
        return previous;
      }
      const next = { ...previous };
      delete next[name];
      return next;
    });
  }

  function clearImageErrors() {
    setImageError(null);
    clearServerError("image_upload_ids");
  }

  function handleAddImageSlot() {
    if (disabled || imageSlots.length >= MAX_STATEMENT_IMAGES) {
      return;
    }
    const key = `problem-image-${nextSlotKeyRef.current}`;
    nextSlotKeyRef.current += 1;
    setImageSlots((previous) => [...previous, { key, uploadId: null }]);
    clearImageErrors();
    setSaved(false);
  }

  function handleSlotUploaded(key: string, uploadId: string) {
    setImageSlots((previous) =>
      previous.map((slot) =>
        slot.key === key ? { ...slot, uploadId } : slot
      )
    );
    clearImageErrors();
    setSaved(false);
  }

  function handleSlotCleared(key: string) {
    setImageSlots((previous) =>
      previous.map((slot) =>
        slot.key === key ? { ...slot, uploadId: null } : slot
      )
    );
    clearImageErrors();
    setSaved(false);
  }

  function handleRemoveSlot(key: string) {
    setImageSlots((previous) =>
      previous.filter((slot) => slot.key !== key)
    );
    clearImageErrors();
    setSaved(false);
  }

  function handleClearExistingChange(clear: boolean) {
    setClearExistingImages(clear);
    clearImageErrors();
    setSaved(false);
  }

  const starterCodeErrorField = (errors: unknown[]) =>
    firstValidationError(errors);

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        event.stopPropagation();
        void form.handleSubmit();
      }}
      className="space-y-6"
    >
      {saved ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-success/40 bg-success/10 p-3 text-sm"
        >
          <CheckCircle2
            className="mt-0.5 size-4 shrink-0 text-success"
            aria-hidden="true"
          />
          <p>Problem updated.</p>
        </div>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Problem details</CardTitle>
          <CardDescription>
            These fields are shown to recruiters in your company problem bank.
            Problem statements are displayed as plain text.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <form.Field name="type">
            {(field) => {
              const error =
                serverErrors.type ||
                firstValidationError(field.state.meta.errors);
              return (
                <div className="space-y-1.5">
                  <Label htmlFor="problem-type">Problem type</Label>
                  <Select
                    id="problem-type"
                    value={field.state.value}
                    disabled={disabled || isEdit}
                    onChange={(event) => {
                      field.handleChange(event.target.value as ProblemType);
                      setServerErrors({});
                      setSaved(false);
                    }}
                    onBlur={field.handleBlur}
                    aria-invalid={Boolean(error)}
                    aria-describedby={
                      error
                        ? "problem-type-error"
                        : isEdit
                          ? "problem-type-hint"
                          : undefined
                    }
                  >
                    {PROBLEM_TYPES.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </Select>
                  {isEdit ? (
                    <p
                      id="problem-type-hint"
                      className="text-xs text-muted-foreground"
                    >
                      Problem type cannot be changed after creation.
                    </p>
                  ) : (
                    <p className="text-xs text-muted-foreground">
                      Coding problems use languages and test cases, MCQ
                      problems use answer options, and written problems use the
                      statement only.
                    </p>
                  )}
                  {error ? (
                    <p
                      id="problem-type-error"
                      role="alert"
                      className="text-sm text-destructive"
                    >
                      {error}
                    </p>
                  ) : null}
                </div>
              );
            }}
          </form.Field>

          <form.Field name="title">
            {(field) => {
              const error =
                serverErrors.title ||
                firstValidationError(field.state.meta.errors);
              return (
                <div className="space-y-1.5">
                  <Label htmlFor="problem-title">Title</Label>
                  <Input
                    id="problem-title"
                    maxLength={MAX_TITLE_LENGTH}
                    placeholder="e.g. Two Sum"
                    disabled={disabled}
                    value={field.state.value}
                    onChange={(event) => {
                      field.handleChange(event.target.value);
                      clearServerError("title");
                      setSaved(false);
                    }}
                    onBlur={field.handleBlur}
                    aria-invalid={Boolean(error)}
                    aria-describedby={
                      error ? "problem-title-error" : undefined
                    }
                  />
                  {error ? (
                    <p
                      id="problem-title-error"
                      role="alert"
                      className="text-sm text-destructive"
                    >
                      {error}
                    </p>
                  ) : null}
                </div>
              );
            }}
          </form.Field>

          <form.Field name="statement">
            {(field) => {
              const error =
                serverErrors.statement ||
                firstValidationError(field.state.meta.errors);
              return (
                <div className="space-y-1.5">
                  <Label htmlFor="problem-statement">Statement</Label>
                  <Textarea
                    id="problem-statement"
                    rows={8}
                    maxLength={MAX_STATEMENT_LENGTH}
                    placeholder="Describe the problem, input format and output format."
                    disabled={disabled}
                    value={field.state.value}
                    onChange={(event) => {
                      field.handleChange(event.target.value);
                      clearServerError("statement");
                      setSaved(false);
                    }}
                    onBlur={field.handleBlur}
                    aria-invalid={Boolean(error)}
                    aria-describedby={
                      error ? "problem-statement-error" : undefined
                    }
                  />
                  <div className="flex justify-between gap-2">
                    <div>
                      {error ? (
                        <p
                          id="problem-statement-error"
                          role="alert"
                          className="text-sm text-destructive"
                        >
                          {error}
                        </p>
                      ) : null}
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {field.state.value.length.toLocaleString("en-US")}/
                      {MAX_STATEMENT_LENGTH.toLocaleString("en-US")}
                    </p>
                  </div>
                </div>
              );
            }}
          </form.Field>

          <div className="grid gap-4 sm:grid-cols-2">
            <form.Field name="difficulty">
              {(field) => {
                const error =
                  serverErrors.difficulty ||
                  firstValidationError(field.state.meta.errors);
                return (
                  <div className="space-y-1.5">
                    <Label htmlFor="problem-difficulty">Difficulty</Label>
                    <Select
                      id="problem-difficulty"
                      value={field.state.value}
                      disabled={disabled}
                      onChange={(event) => {
                        field.handleChange(
                          event.target
                            .value as ProblemFormValues["difficulty"]
                        );
                        clearServerError("difficulty");
                        setSaved(false);
                      }}
                      onBlur={field.handleBlur}
                      aria-invalid={Boolean(error)}
                      aria-describedby={
                        error ? "problem-difficulty-error" : undefined
                      }
                    >
                      {DIFFICULTIES.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </Select>
                    {error ? (
                      <p
                        id="problem-difficulty-error"
                        role="alert"
                        className="text-sm text-destructive"
                      >
                        {error}
                      </p>
                    ) : null}
                  </div>
                );
              }}
            </form.Field>

            <form.Field name="points">
              {(field) => {
                const error =
                  serverErrors.points ||
                  firstValidationError(field.state.meta.errors);
                return (
                  <div className="space-y-1.5">
                    <Label htmlFor="problem-points">Points</Label>
                    <Input
                      id="problem-points"
                      type="number"
                      inputMode="numeric"
                      min={MIN_POINTS}
                      max={MAX_POINTS}
                      step={1}
                      value={field.state.value}
                      disabled={disabled}
                      onChange={(event) => {
                        field.handleChange(event.target.value);
                        clearServerError("points");
                        setSaved(false);
                      }}
                      onBlur={field.handleBlur}
                      aria-invalid={Boolean(error)}
                      aria-describedby={
                        error ? "problem-points-error" : "problem-points-hint"
                      }
                    />
                    <p
                      id="problem-points-hint"
                      className="text-xs text-muted-foreground"
                    >
                      Whole number from {MIN_POINTS} to {MAX_POINTS}.
                    </p>
                    {error ? (
                      <p
                        id="problem-points-error"
                        role="alert"
                        className="text-sm text-destructive"
                      >
                        {error}
                      </p>
                    ) : null}
                  </div>
                );
              }}
            </form.Field>
          </div>

          <form.Field name="tags">
            {(field) => {
              const error =
                serverErrors.tags ||
                firstValidationError(field.state.meta.errors);
              return (
                <div className="space-y-1.5">
                  <Label htmlFor="problem-tags">Tags</Label>
                  <TagInput
                    id="problem-tags"
                    value={field.state.value}
                    onChange={(nextTags) => {
                      field.handleChange(nextTags);
                      clearServerError("tags");
                      setSaved(false);
                    }}
                    maxItems={MAX_PROBLEM_TAGS}
                    maxLength={MAX_TAG_LENGTH}
                    disabled={disabled}
                    suggestions={tags.map((tag) => tag.name)}
                    placeholder="e.g. arrays, dynamic programming"
                    aria-invalid={Boolean(error)}
                    aria-describedby={
                      error ? "problem-tags-error" : undefined
                    }
                  />
                  {error ? (
                    <p
                      id="problem-tags-error"
                      role="alert"
                      className="text-sm text-destructive"
                    >
                      {error}
                    </p>
                  ) : null}
                </div>
              );
            }}
          </form.Field>

          <div className="space-y-2">
            <Label>Statement images</Label>
            <StatementImagesEditor
              existingUrls={currentImages.map((image) => image.url)}
              slots={imageSlots}
              clearExisting={clearExistingImages}
              disabled={disabled}
              error={imageError || serverErrors.image_upload_ids || null}
              onAddSlot={handleAddImageSlot}
              onSlotUploaded={handleSlotUploaded}
              onSlotCleared={handleSlotCleared}
              onRemoveSlot={handleRemoveSlot}
              onClearExistingChange={handleClearExistingChange}
            />
          </div>
        </CardContent>
      </Card>

      <form.Subscribe selector={(state) => state.values.type}>
        {(problemType) => {
          if (problemType === "coding") {
            return (
              <>
                <Card>
                  <CardHeader>
                    <CardTitle>Coding settings</CardTitle>
                    <CardDescription>
                      Configure constraints, allowed languages, starter code and
                      execution limits for coding submissions.
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-6">
                    <form.Field name="constraints">
                      {(field) => {
                        const error =
                          serverErrors.constraints ||
                          firstValidationError(field.state.meta.errors);
                        return (
                          <div className="space-y-1.5">
                            <Label htmlFor="problem-constraints">
                              Constraints
                            </Label>
                            <Textarea
                              id="problem-constraints"
                              rows={4}
                              maxLength={MAX_CONSTRAINTS_LENGTH}
                              placeholder="e.g. 1 <= nums.length <= 10^4"
                              disabled={disabled}
                              value={field.state.value}
                              onChange={(event) => {
                                field.handleChange(event.target.value);
                                clearServerError("constraints");
                                setSaved(false);
                              }}
                              onBlur={field.handleBlur}
                              aria-invalid={Boolean(error)}
                              aria-describedby={
                                error
                                  ? "problem-constraints-error"
                                  : undefined
                              }
                            />
                            <div className="flex justify-between gap-2">
                              <div>
                                {error ? (
                                  <p
                                    id="problem-constraints-error"
                                    role="alert"
                                    className="text-sm text-destructive"
                                  >
                                    {error}
                                  </p>
                                ) : null}
                              </div>
                              <p className="text-xs text-muted-foreground">
                                {field.state.value.length.toLocaleString(
                                  "en-US"
                                )}
                                /
                                {MAX_CONSTRAINTS_LENGTH.toLocaleString(
                                  "en-US"
                                )}
                              </p>
                            </div>
                          </div>
                        );
                      }}
                    </form.Field>

                    <div className="grid gap-4 sm:grid-cols-2">
                      <form.Field name="time_limit_ms">
                        {(field) => {
                          const error =
                            serverErrors.time_limit_ms ||
                            firstValidationError(field.state.meta.errors);
                          return (
                            <div className="space-y-1.5">
                              <Label htmlFor="problem-time-limit">
                                Time limit (ms)
                              </Label>
                              <Input
                                id="problem-time-limit"
                                type="number"
                                inputMode="numeric"
                                min={MIN_TIME_LIMIT_MS}
                                max={MAX_TIME_LIMIT_MS}
                                step={1}
                                value={field.state.value}
                                disabled={disabled}
                                onChange={(event) => {
                                  field.handleChange(event.target.value);
                                  clearServerError("time_limit_ms");
                                  setSaved(false);
                                }}
                                onBlur={field.handleBlur}
                                aria-invalid={Boolean(error)}
                                aria-describedby={
                                  error
                                    ? "problem-time-limit-error"
                                    : "problem-time-limit-hint"
                                }
                              />
                              <p
                                id="problem-time-limit-hint"
                                className="text-xs text-muted-foreground"
                              >
                                Whole number from{" "}
                                {MIN_TIME_LIMIT_MS.toLocaleString("en-US")} to{" "}
                                {MAX_TIME_LIMIT_MS.toLocaleString("en-US")} ms.
                              </p>
                              {error ? (
                                <p
                                  id="problem-time-limit-error"
                                  role="alert"
                                  className="text-sm text-destructive"
                                >
                                  {error}
                                </p>
                              ) : null}
                            </div>
                          );
                        }}
                      </form.Field>

                      <form.Field name="memory_limit_mb">
                        {(field) => {
                          const error =
                            serverErrors.memory_limit_mb ||
                            firstValidationError(field.state.meta.errors);
                          return (
                            <div className="space-y-1.5">
                              <Label htmlFor="problem-memory-limit">
                                Memory limit (MB)
                              </Label>
                              <Input
                                id="problem-memory-limit"
                                type="number"
                                inputMode="numeric"
                                min={MIN_MEMORY_LIMIT_MB}
                                max={MAX_MEMORY_LIMIT_MB}
                                step={1}
                                value={field.state.value}
                                disabled={disabled}
                                onChange={(event) => {
                                  field.handleChange(event.target.value);
                                  clearServerError("memory_limit_mb");
                                  setSaved(false);
                                }}
                                onBlur={field.handleBlur}
                                aria-invalid={Boolean(error)}
                                aria-describedby={
                                  error
                                    ? "problem-memory-limit-error"
                                    : "problem-memory-limit-hint"
                                }
                              />
                              <p
                                id="problem-memory-limit-hint"
                                className="text-xs text-muted-foreground"
                              >
                                Whole number from {MIN_MEMORY_LIMIT_MB} to{" "}
                                {MAX_MEMORY_LIMIT_MB} MB.
                              </p>
                              {error ? (
                                <p
                                  id="problem-memory-limit-error"
                                  role="alert"
                                  className="text-sm text-destructive"
                                >
                                  {error}
                                </p>
                              ) : null}
                            </div>
                          );
                        }}
                      </form.Field>
                    </div>

                    <form.Field name="allowed_languages">
                      {(field) => {
                        const error =
                          serverErrors.allowed_languages ||
                          firstValidationError(field.state.meta.errors);
                        return (
                          <fieldset className="space-y-2">
                            <legend className="text-sm font-medium">
                              Allowed languages
                            </legend>
                            <div className="flex flex-wrap gap-4">
                              {LANGUAGES.map((language) => {
                                const checked = field.state.value.includes(
                                  language.value
                                );
                                return (
                                  <label
                                    key={language.value}
                                    className="flex items-center gap-2 text-sm"
                                  >
                                    <input
                                      type="checkbox"
                                      className="size-4 accent-[var(--color-primary)]"
                                      checked={checked}
                                      disabled={disabled}
                                      onChange={(event) => {
                                        const nextLanguages: LanguageCode[] =
                                          event.target.checked
                                            ? [
                                                ...field.state.value,
                                                language.value,
                                              ]
                                            : field.state.value.filter(
                                                (code) =>
                                                  code !== language.value
                                              );
                                        field.handleChange(nextLanguages);
                                        const starterCode =
                                          form.getFieldValue("starter_code");
                                        if (event.target.checked) {
                                          if (
                                            !(language.value in starterCode)
                                          ) {
                                            form.setFieldValue("starter_code", {
                                              ...starterCode,
                                              [language.value]: "",
                                            });
                                          }
                                        } else if (
                                          language.value in starterCode
                                        ) {
                                          const nextStarterCode = {
                                            ...starterCode,
                                          };
                                          delete nextStarterCode[
                                            language.value
                                          ];
                                          form.setFieldValue(
                                            "starter_code",
                                            nextStarterCode
                                          );
                                        }
                                        clearServerError(
                                          "allowed_languages"
                                        );
                                        clearServerError("starter_code");
                                        setSaved(false);
                                      }}
                                    />
                                    {language.label}
                                  </label>
                                );
                              })}
                            </div>
                            {error ? (
                              <p
                                role="alert"
                                className="text-sm text-destructive"
                              >
                                {error}
                              </p>
                            ) : null}
                          </fieldset>
                        );
                      }}
                    </form.Field>

                    <form.Field name="starter_code">
                      {(field) => {
                        const error =
                          serverErrors.starter_code ||
                          starterCodeErrorField(field.state.meta.errors);
                        return (
                          <div className="space-y-3">
                            <div>
                              <p className="text-sm font-medium">
                                Starter code
                              </p>
                              <p className="text-xs text-muted-foreground">
                                Optional starter code shown to candidates for
                                each selected language.
                              </p>
                            </div>
                            <form.Subscribe
                              selector={(state) =>
                                state.values.allowed_languages
                              }
                            >
                              {(allowedLanguages) =>
                                allowedLanguages.length === 0 ? (
                                  <p className="rounded-lg border border-dashed px-4 py-3 text-sm text-muted-foreground">
                                    Select at least one allowed language to add
                                    starter code.
                                  </p>
                                ) : (
                                  <div className="space-y-4">
                                    {allowedLanguages.map((language) => {
                                      const meta = LANGUAGES.find(
                                        (item) => item.value === language
                                      );
                                      const textareaId = `problem-starter-code-${language}`;
                                      return (
                                        <div
                                          key={language}
                                          className="space-y-1.5"
                                        >
                                          <Label htmlFor={textareaId}>
                                            {meta?.label ?? language} starter
                                            code
                                          </Label>
                                          <Textarea
                                            id={textareaId}
                                            rows={6}
                                            maxLength={
                                              MAX_STARTER_CODE_LENGTH
                                            }
                                            className="font-mono text-sm"
                                            value={
                                              field.state.value[language] ??
                                              ""
                                            }
                                            disabled={disabled}
                                            placeholder={`Starter code for ${meta?.label ?? language}`}
                                            onChange={(event) => {
                                              field.handleChange({
                                                ...field.state.value,
                                                [language]:
                                                  event.target.value,
                                              });
                                              clearServerError("starter_code");
                                              setSaved(false);
                                            }}
                                          />
                                        </div>
                                      );
                                    })}
                                  </div>
                                )
                              }
                            </form.Subscribe>
                            {error ? (
                              <p
                                role="alert"
                                className="text-sm text-destructive"
                              >
                                {error}
                              </p>
                            ) : null}
                          </div>
                        );
                      }}
                    </form.Field>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle>Test cases</CardTitle>
                    <CardDescription>
                      Sample cases are visible in Run; hidden cases are used
                      only by the judge. Aim for at least one sample and one
                      hidden case before publishing assessments.
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <form.Field name="test_cases">
                      {(field) => (
                        <TestCasesEditor
                          testCases={field.state.value}
                          disabled={disabled}
                          error={
                            serverErrors.test_cases ||
                            firstValidationError(field.state.meta.errors) ||
                            null
                          }
                          onChange={(testCases) => {
                            field.handleChange(testCases);
                            clearServerError("test_cases");
                            setSaved(false);
                          }}
                        />
                      )}
                    </form.Field>
                  </CardContent>
                </Card>
              </>
            );
          }

          if (problemType === "mcq") {
            return (
              <Card>
                <CardHeader>
                  <CardTitle>Answer options</CardTitle>
                  <CardDescription>
                    Add between 2 and 10 ordered options and mark the correct
                    answer. Single-answer questions require exactly one correct
                    option; multiple-answer questions require at least one.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-6">
                  <form.Field name="allow_multiple_answers">
                    {(field) => {
                      const error =
                        serverErrors.allow_multiple_answers ||
                        firstValidationError(field.state.meta.errors);
                      return (
                        <div className="space-y-1.5">
                          <label className="flex items-start gap-3 rounded-lg border p-3 text-sm">
                            <input
                              type="checkbox"
                              className="mt-0.5 size-4 accent-[var(--color-primary)]"
                              checked={field.state.value}
                              disabled={disabled}
                              onChange={(event) => {
                                const allowMultiple = event.target.checked;
                                field.handleChange(allowMultiple);
                                if (!allowMultiple) {
                                  const options =
                                    form.getFieldValue("options");
                                  const firstCorrectIndex =
                                    options.findIndex(
                                      (option) => option.is_correct
                                    );
                                  if (firstCorrectIndex > -1) {
                                    form.setFieldValue(
                                      "options",
                                      options.map((option, index) => ({
                                        ...option,
                                        is_correct:
                                          index === firstCorrectIndex,
                                      }))
                                    );
                                  }
                                }
                                clearServerError("allow_multiple_answers");
                                clearServerError("options");
                                setSaved(false);
                              }}
                              aria-invalid={Boolean(error)}
                            />
                            <span>
                              <span className="block font-medium">
                                Allow multiple correct answers
                              </span>
                              <span className="block text-xs text-muted-foreground">
                                Leave unchecked for single-answer questions with
                                exactly one correct option.
                              </span>
                            </span>
                          </label>
                          {error ? (
                            <p
                              role="alert"
                              className="text-sm text-destructive"
                            >
                              {error}
                            </p>
                          ) : null}
                        </div>
                      );
                    }}
                  </form.Field>

                  <form.Field name="options">
                    {(field) => (
                      <form.Subscribe
                        selector={(state) =>
                          state.values.allow_multiple_answers
                        }
                      >
                        {(allowMultipleAnswers) => (
                          <McqOptionsEditor
                            options={field.state.value}
                            allowMultipleAnswers={allowMultipleAnswers}
                            disabled={disabled}
                            error={
                              serverErrors.options ||
                              firstValidationError(field.state.meta.errors) ||
                              null
                            }
                            onChange={(options) => {
                              field.handleChange(options);
                              clearServerError("options");
                              setSaved(false);
                            }}
                          />
                        )}
                      </form.Subscribe>
                    )}
                  </form.Field>
                </CardContent>
              </Card>
            );
          }

          return null;
        }}
      </form.Subscribe>

      <Card>
        <CardContent className="space-y-4 p-4">
          {serverErrors.non_field_errors ? (
            <p role="alert" className="text-sm text-destructive">
              {serverErrors.non_field_errors}
            </p>
          ) : null}

          {!disabled ? (
            <div className="flex flex-wrap items-center justify-end gap-3">
              <Button asChild variant="outline">
                <Link href="/recruiter/problems">Cancel</Link>
              </Button>
              <form.Subscribe
                selector={(state) =>
                  [state.canSubmit, state.isSubmitting] as const
                }
              >
                {([canSubmit, isSubmitting]) => (
                  <Button type="submit" disabled={!canSubmit || isSubmitting}>
                    {isSubmitting ? (
                      <Loader2
                        className="size-4 animate-spin"
                        aria-hidden="true"
                      />
                    ) : null}
                    {isEdit
                      ? isSubmitting
                        ? "Saving changes..."
                        : "Save changes"
                      : isSubmitting
                        ? "Creating problem..."
                        : "Create problem"}
                  </Button>
                )}
              </form.Subscribe>
            </div>
          ) : (
            <div className="flex justify-end">
              <Button asChild variant="outline">
                <Link href="/recruiter/problems">Back to problem bank</Link>
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </form>
  );
}
