"use client";

import { useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowLeft, ArrowRight, Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { DetailsStep } from "@/components/modules/assessments/details-step";
import { PublishStep } from "@/components/modules/assessments/publish-step";
import { QuestionsStep } from "@/components/modules/assessments/questions-step";
import { ReviewStep } from "@/components/modules/assessments/review-step";
import { ScoringStep } from "@/components/modules/assessments/scoring-step";
import {
  ASSESSMENT_WIZARD_STEPS,
  WizardSteps,
} from "@/components/modules/assessments/wizard-steps";
import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/apiClient";
import { ApiError, mapApiErrors } from "@/lib/errors";
import {
  getAssessmentPublishIssues,
  parseWholeNumberInput,
  validateAssessmentDetails,
  validateAssessmentQuestions,
  validateAssessmentScoring,
  type AssessmentDetailsValues,
  type AssessmentScoringValues,
} from "@/lib/validations/assessment";
import type { PaginatedData } from "@/types/api";
import {
  DEFAULT_ASSESSMENT_DURATION_MINUTES,
  DEFAULT_ASSESSMENT_PASS_MARK,
  MAX_ASSESSMENT_QUESTION_POINTS,
  MAX_ASSESSMENT_QUESTIONS,
  MAX_ASSESSMENT_DURATION_MINUTES,
  MAX_ASSESSMENT_PASS_MARK,
  MIN_ASSESSMENT_DURATION_MINUTES,
  MIN_ASSESSMENT_PASS_MARK,
  MIN_ASSESSMENT_QUESTION_POINTS,
  type AssessmentCreatePayload,
  type AssessmentDetail,
  type AssessmentQuestionDraft,
} from "@/types/assessment";
import type { ProblemListItem } from "@/types/problem";

interface AssessmentWizardProps {
  initialAssessment: AssessmentDetail | null;
  initialProblems: PaginatedData<ProblemListItem>;
  isDemo: boolean;
}

function initialDetails(
  assessment: AssessmentDetail | null
): AssessmentDetailsValues {
  if (!assessment) {
    return {
      title: "",
      instructions: "",
      duration_minutes: String(DEFAULT_ASSESSMENT_DURATION_MINUTES),
    };
  }
  return {
    title: assessment.title,
    instructions: assessment.instructions,
    duration_minutes: String(assessment.duration_minutes),
  };
}

function initialScoring(
  assessment: AssessmentDetail | null
): AssessmentScoringValues {
  if (!assessment) {
    return {
      pass_mark: String(DEFAULT_ASSESSMENT_PASS_MARK),
      shuffle_questions: false,
      shuffle_options: false,
    };
  }
  return {
    pass_mark: String(assessment.pass_mark),
    shuffle_questions: assessment.shuffle_questions,
    shuffle_options: assessment.shuffle_options,
  };
}

function initialQuestions(
  assessment: AssessmentDetail | null
): AssessmentQuestionDraft[] {
  if (!assessment) {
    return [];
  }
  return [...assessment.questions]
    .sort((first, second) => first.order - second.order)
    .map((question) => ({
      problem_id: question.problem_id,
      title: question.problem.title,
      type: question.problem.type,
      difficulty: question.problem.difficulty,
      problem_points: question.problem.points,
      points: String(question.points),
      sample_test_case_count: question.problem.sample_test_case_count,
      hidden_test_case_count: question.problem.hidden_test_case_count,
      option_count: question.problem.option_count,
      source: question.source,
      problem: question.problem,
    }));
}

export function AssessmentWizard({
  initialAssessment,
  initialProblems,
  isDemo,
}: AssessmentWizardProps) {
  const router = useRouter();
  const queryClient = useQueryClient();

  const [step, setStep] = useState(1);
  const [assessmentId, setAssessmentId] = useState<string | null>(
    initialAssessment?.id ?? null
  );
  const [details, setDetails] = useState<AssessmentDetailsValues>(() =>
    initialDetails(initialAssessment)
  );
  const [scoring, setScoring] = useState<AssessmentScoringValues>(() =>
    initialScoring(initialAssessment)
  );
  const [questions, setQuestions] = useState<AssessmentQuestionDraft[]>(() =>
    initialQuestions(initialAssessment)
  );
  const [questionsDirty, setQuestionsDirty] = useState(false);
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({});
  const [localErrors, setLocalErrors] = useState<Record<string, string>>({});
  const [actionError, setActionError] = useState<string | null>(null);
  const [errorList, setErrorList] = useState<string[]>([]);
  const [isSaving, setIsSaving] = useState(false);
  const [isPublishing, setIsPublishing] = useState(false);

  const busy = isSaving || isPublishing;
  const controlsDisabled = isDemo || busy;
  const stepErrors = { ...serverErrors, ...localErrors };
  const questionValidation = validateAssessmentQuestions(questions);
  const totalPoints = questions.reduce((sum, question) => {
    const parsed = parseWholeNumberInput(
      question.points,
      MIN_ASSESSMENT_QUESTION_POINTS,
      MAX_ASSESSMENT_QUESTION_POINTS
    );
    return parsed === null ? sum : sum + parsed;
  }, 0);

  const durationValue = parseWholeNumberInput(
    details.duration_minutes,
    MIN_ASSESSMENT_DURATION_MINUTES,
    MAX_ASSESSMENT_DURATION_MINUTES
  );
  const passMarkValue = parseWholeNumberInput(
    scoring.pass_mark,
    MIN_ASSESSMENT_PASS_MARK,
    MAX_ASSESSMENT_PASS_MARK
  );
  const publishIssues = getAssessmentPublishIssues({
    title: details.title,
    duration_minutes: durationValue ?? Number.NaN,
    pass_mark: passMarkValue ?? Number.NaN,
    questions: questions.map((question) => ({
      title: question.title,
      type: question.type,
      points:
        parseWholeNumberInput(
          question.points,
          MIN_ASSESSMENT_QUESTION_POINTS,
          MAX_ASSESSMENT_QUESTION_POINTS
        ) ?? Number.NaN,
      sample_test_case_count: question.sample_test_case_count,
      hidden_test_case_count: question.hidden_test_case_count,
    })),
  });

  function buildDetailsPayload(): AssessmentCreatePayload {
    return {
      title: details.title.trim(),
      instructions: details.instructions,
      duration_minutes: durationValue ?? DEFAULT_ASSESSMENT_DURATION_MINUTES,
    };
  }

  function buildScoringPayload(): {
    pass_mark: number;
    shuffle_questions: boolean;
    shuffle_options: boolean;
  } {
    return {
      pass_mark: passMarkValue ?? DEFAULT_ASSESSMENT_PASS_MARK,
      shuffle_questions: scoring.shuffle_questions,
      shuffle_options: scoring.shuffle_options,
    };
  }

  function clearErrors() {
    setServerErrors({});
    setLocalErrors({});
    setActionError(null);
    setErrorList([]);
  }

  function clearFieldError(field: string) {
    setServerErrors((previous) => {
      if (!(field in previous)) {
        return previous;
      }
      const next = { ...previous };
      delete next[field];
      return next;
    });
    setLocalErrors((previous) => {
      if (!(field in previous)) {
        return previous;
      }
      const next = { ...previous };
      delete next[field];
      return next;
    });
    setActionError(null);
    setErrorList([]);
  }

  function clearQuestionErrors() {
    setServerErrors((previous) => {
      if (!("questions" in previous)) {
        return previous;
      }
      const next = { ...previous };
      delete next.questions;
      return next;
    });
    setActionError(null);
    setErrorList([]);
  }

  function applyApiError(error: unknown, fallback: string) {
    if (error instanceof ApiError) {
      const mapped = mapApiErrors(error);
      setServerErrors(mapped);
      const messages = error.errors
        .map((item) => item.message)
        .filter(Boolean);
      setErrorList(messages);
      const primary =
        mapped.non_field_errors ??
        (messages.length === 1 ? messages[0] : null) ??
        messages[0] ??
        (error.message === "Validation failed"
          ? "Please fix the highlighted fields."
          : error.message);
      setActionError(primary);
      toast.error(
        error.message === "Validation failed"
          ? "Please fix the highlighted fields."
          : error.message
      );
    } else {
      setServerErrors({});
      setErrorList([]);
      setActionError(fallback);
      toast.error(fallback);
    }
  }

  async function createDraft(): Promise<AssessmentDetail | null> {
    try {
      const payload: AssessmentCreatePayload = {
        ...buildDetailsPayload(),
        ...buildScoringPayload(),
      };
      const created = await apiClient<AssessmentDetail>("/assessments", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setAssessmentId(created.id);
      await queryClient.invalidateQueries({ queryKey: ["assessments"] });
      return created;
    } catch (error) {
      applyApiError(error, "Could not save the draft. Please try again.");
      return null;
    }
  }

  async function persistDetails(
    id: string | null
  ): Promise<string | null> {
    if (isDemo) {
      return id;
    }
    if (!id) {
      const created = await createDraft();
      return created?.id ?? null;
    }
    try {
      const updated = await apiClient<AssessmentDetail>(
        `/assessments/${id}`,
        {
          method: "PATCH",
          body: JSON.stringify(buildDetailsPayload()),
        }
      );
      await queryClient.invalidateQueries({ queryKey: ["assessments"] });
      return updated.id;
    } catch (error) {
      applyApiError(error, "Could not save assessment details. Please try again.");
      return null;
    }
  }

  async function persistScoring(
    id: string | null
  ): Promise<string | null> {
    if (isDemo) {
      return id;
    }
    if (!id) {
      const created = await createDraft();
      return created?.id ?? null;
    }
    try {
      const updated = await apiClient<AssessmentDetail>(
        `/assessments/${id}`,
        {
          method: "PATCH",
          body: JSON.stringify(buildScoringPayload()),
        }
      );
      await queryClient.invalidateQueries({ queryKey: ["assessments"] });
      return updated.id;
    } catch (error) {
      applyApiError(error, "Could not save scoring settings. Please try again.");
      return null;
    }
  }

  async function persistQuestions(id: string): Promise<boolean> {
    try {
      const items = questions.map((question) => ({
        problem_id: question.problem_id,
        points:
          parseWholeNumberInput(
            question.points,
            MIN_ASSESSMENT_QUESTION_POINTS,
            MAX_ASSESSMENT_QUESTION_POINTS
          ) ?? MIN_ASSESSMENT_QUESTION_POINTS,
      }));
      const updated = await apiClient<AssessmentDetail>(
        `/assessments/${id}/questions`,
        {
          method: "PUT",
          body: JSON.stringify({ questions: items }),
        }
      );
      const byProblemId = new Map(
        updated.questions.map((question) => [question.problem_id, question])
      );
      setQuestions((previous) =>
        previous.map((question) => {
          const persisted = byProblemId.get(question.problem_id);
          if (!persisted) {
            return question;
          }
          return {
            ...question,
            title: persisted.problem.title,
            type: persisted.problem.type,
            difficulty: persisted.problem.difficulty,
            problem_points: persisted.problem.points,
            points: String(persisted.points),
            sample_test_case_count: persisted.problem.sample_test_case_count,
            hidden_test_case_count: persisted.problem.hidden_test_case_count,
            option_count: persisted.problem.option_count,
            source: persisted.source,
            problem: persisted.problem,
          };
        })
      );
      setQuestionsDirty(false);
      await queryClient.invalidateQueries({ queryKey: ["assessments"] });
      return true;
    } catch (error) {
      applyApiError(
        error,
        "Could not save assessment questions. Please try again."
      );
      return false;
    }
  }

  async function persistAll(): Promise<string | null> {
    let id = assessmentId;
    if (!id) {
      const created = await createDraft();
      if (!created) {
        return null;
      }
      id = created.id;
    }
    const detailsId = await persistDetails(id);
    if (!detailsId) {
      return null;
    }
    id = detailsId;
    const scoringId = await persistScoring(id);
    if (!scoringId) {
      return null;
    }
    id = scoringId;
    if (questionsDirty) {
      const saved = await persistQuestions(id);
      if (!saved) {
        return null;
      }
    }
    return id;
  }

  function handleBack() {
    if (step <= 1 || busy) {
      return;
    }
    setStep(step - 1);
    setLocalErrors({});
    setActionError(null);
    setErrorList([]);
  }

  async function handleNext() {
    if (step >= 5 || busy) {
      return;
    }
    setActionError(null);
    setErrorList([]);
    if (isDemo) {
      setStep(step + 1);
      return;
    }

    if (step === 1) {
      const validation = validateAssessmentDetails(details);
      setLocalErrors(validation);
      if (Object.keys(validation).length > 0) {
        setActionError("Please fix the highlighted fields.");
        return;
      }
      setIsSaving(true);
      try {
        const id = await persistDetails(assessmentId);
        if (!id) {
          return;
        }
        setStep(2);
      } finally {
        setIsSaving(false);
      }
      return;
    }

    if (step === 2) {
      if (questionValidation.hasErrors) {
        setActionError("Please fix the highlighted question settings.");
        return;
      }
      setIsSaving(true);
      try {
        let id = assessmentId;
        if (!id) {
          const created = await createDraft();
          if (!created) {
            return;
          }
          id = created.id;
        }
        if (questionsDirty) {
          const saved = await persistQuestions(id);
          if (!saved) {
            return;
          }
        }
        setLocalErrors({});
        setStep(3);
      } finally {
        setIsSaving(false);
      }
      return;
    }

    if (step === 3) {
      const validation = validateAssessmentScoring(scoring);
      setLocalErrors(validation);
      if (Object.keys(validation).length > 0) {
        setActionError("Please fix the highlighted fields.");
        return;
      }
      setIsSaving(true);
      try {
        let id = assessmentId;
        if (!id) {
          const created = await createDraft();
          if (!created) {
            return;
          }
          id = created.id;
        } else {
          const savedId = await persistScoring(id);
          if (!savedId) {
            return;
          }
          id = savedId;
        }
        setStep(4);
      } finally {
        setIsSaving(false);
      }
      return;
    }

    if (step === 4) {
      setStep(5);
    }
  }

  function handleDetailsChange(
    values: AssessmentDetailsValues,
    changedField: string
  ) {
    setDetails(values);
    clearFieldError(changedField);
  }

  function handleScoringChange(
    values: AssessmentScoringValues,
    changedField: string
  ) {
    setScoring(values);
    clearFieldError(changedField);
  }

  function handleAddProblem(problem: ProblemListItem) {
    if (isDemo || busy) {
      return;
    }
    setQuestions((previous) => {
      if (
        previous.some((question) => question.problem_id === problem.id) ||
        previous.length >= MAX_ASSESSMENT_QUESTIONS
      ) {
        return previous;
      }
      return [
        ...previous,
        {
          problem_id: problem.id,
          title: problem.title,
          type: problem.type,
          difficulty: problem.difficulty,
          problem_points: problem.points,
          points: String(problem.points),
          sample_test_case_count: problem.sample_test_case_count,
          hidden_test_case_count: problem.hidden_test_case_count,
          option_count: problem.option_count,
        },
      ];
    });
    setQuestionsDirty(true);
    clearQuestionErrors();
  }

  function handleRemoveQuestion(problemId: string) {
    setQuestions((previous) =>
      previous.filter((question) => question.problem_id !== problemId)
    );
    setQuestionsDirty(true);
    clearQuestionErrors();
  }

  function handleMoveQuestion(
    problemId: string,
    direction: "up" | "down"
  ) {
    setQuestions((previous) => {
      const index = previous.findIndex(
        (question) => question.problem_id === problemId
      );
      if (index === -1) {
        return previous;
      }
      const targetIndex = direction === "up" ? index - 1 : index + 1;
      if (targetIndex < 0 || targetIndex >= previous.length) {
        return previous;
      }
      const next = [...previous];
      [next[index], next[targetIndex]] = [next[targetIndex], next[index]];
      return next;
    });
    setQuestionsDirty(true);
    clearQuestionErrors();
  }

  function handleChangeQuestionPoints(problemId: string, points: string) {
    setQuestions((previous) =>
      previous.map((question) =>
        question.problem_id === problemId ? { ...question, points } : question
      )
    );
    setQuestionsDirty(true);
    clearQuestionErrors();
  }

  function handleEditStep(targetStep: number) {
    setStep(targetStep);
    setLocalErrors({});
    setActionError(null);
    setErrorList([]);
  }

  async function handleSaveDraft() {
    if (isDemo || busy) {
      return;
    }
    setActionError(null);
    setErrorList([]);

    const detailsValidation = validateAssessmentDetails(details);
    if (Object.keys(detailsValidation).length > 0) {
      setLocalErrors(detailsValidation);
      setActionError("Please fix the highlighted assessment details.");
      setStep(1);
      return;
    }
    const scoringValidation = validateAssessmentScoring(scoring);
    if (Object.keys(scoringValidation).length > 0) {
      setLocalErrors(scoringValidation);
      setActionError("Please fix the highlighted scoring settings.");
      setStep(3);
      return;
    }
    if (questionValidation.hasErrors) {
      setActionError("Please fix the highlighted question settings.");
      setStep(2);
      return;
    }

    setLocalErrors({});
    setIsSaving(true);
    try {
      const id = await persistAll();
      if (!id) {
        return;
      }
      toast.success("Draft saved.");
      await queryClient.invalidateQueries({ queryKey: ["assessments"] });
    } finally {
      setIsSaving(false);
    }
  }

  async function handlePublish() {
    if (isDemo || busy) {
      return;
    }
    if (publishIssues.length > 0) {
      setActionError("Resolve the publish checklist issues before publishing.");
      toast.error("Fix the publish checklist issues before publishing.");
      return;
    }
    const detailsValidation = validateAssessmentDetails(details);
    if (Object.keys(detailsValidation).length > 0) {
      setLocalErrors(detailsValidation);
      setActionError("Please fix the highlighted assessment details.");
      setStep(1);
      return;
    }
    const scoringValidation = validateAssessmentScoring(scoring);
    if (Object.keys(scoringValidation).length > 0) {
      setLocalErrors(scoringValidation);
      setActionError("Please fix the highlighted scoring settings.");
      setStep(3);
      return;
    }
    if (questionValidation.hasErrors) {
      setActionError("Please fix the highlighted question settings.");
      setStep(2);
      return;
    }

    clearErrors();
    setIsPublishing(true);
    try {
      const id = await persistAll();
      if (!id) {
        return;
      }
      try {
        const published = await apiClient<AssessmentDetail>(
          `/assessments/${id}/publish`,
          {
            method: "POST",
            body: JSON.stringify({}),
          }
        );
        toast.success("Assessment published.");
        await queryClient.invalidateQueries({ queryKey: ["assessments"] });
        router.push(`/recruiter/assessments/${published.id}`);
        router.refresh();
      } catch (error) {
        applyApiError(
          error,
          "Could not publish the assessment. Please try again."
        );
      }
    } finally {
      setIsPublishing(false);
    }
  }

  const visibleErrors = errorList.length > 0 ? errorList : actionError ? [actionError] : [];

  return (
    <div className="space-y-6">
      <WizardSteps currentStep={step} />

      <h2 className="sr-only">
        Step {step} of {ASSESSMENT_WIZARD_STEPS.length}:{" "}
        {ASSESSMENT_WIZARD_STEPS[step - 1]?.title}
      </h2>

      {visibleErrors.length > 0 ? (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm"
        >
          <AlertTriangle
            className="mt-0.5 size-4 shrink-0 text-destructive"
            aria-hidden="true"
          />
          <div className="min-w-0 space-y-1">
            <p className="font-medium">Please review the following</p>
            {visibleErrors.length === 1 ? (
              <p className="text-muted-foreground">{visibleErrors[0]}</p>
            ) : (
              <ul className="list-disc space-y-1 pl-5 text-muted-foreground">
                {visibleErrors.map((message, index) => (
                  <li key={`${index}-${message}`}>{message}</li>
                ))}
              </ul>
            )}
          </div>
        </div>
      ) : null}

      {step === 1 ? (
        <DetailsStep
          values={details}
          errors={stepErrors}
          disabled={controlsDisabled}
          onChange={handleDetailsChange}
        />
      ) : null}

      {step === 2 ? (
        <QuestionsStep
          questions={questions}
          validation={questionValidation}
          totalPoints={totalPoints}
          disabled={controlsDisabled}
          initialProblems={initialProblems}
          onAddProblem={handleAddProblem}
          onRemove={handleRemoveQuestion}
          onMove={handleMoveQuestion}
          onChangePoints={handleChangeQuestionPoints}
        />
      ) : null}

      {step === 3 ? (
        <ScoringStep
          values={scoring}
          totalPoints={totalPoints}
          errors={stepErrors}
          disabled={controlsDisabled}
          onChange={handleScoringChange}
        />
      ) : null}

      {step === 4 ? (
        <ReviewStep
          details={details}
          scoring={scoring}
          questions={questions}
          totalPoints={totalPoints}
          issues={publishIssues}
          onEditStep={handleEditStep}
        />
      ) : null}

      {step === 5 ? (
        <PublishStep
          issues={publishIssues}
          serverIssues={errorList}
          isDemo={isDemo}
          isSaving={isSaving}
          isPublishing={isPublishing}
          onSaveDraft={() => void handleSaveDraft()}
          onPublish={() => void handlePublish()}
        />
      ) : null}

      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
        <Button
          type="button"
          variant="outline"
          disabled={step === 1 || busy}
          onClick={handleBack}
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          Back
        </Button>
        {step < 5 ? (
          <Button
            type="button"
            disabled={busy}
            onClick={() => void handleNext()}
          >
            {isSaving ? (
              <Loader2 className="size-4 animate-spin" aria-hidden="true" />
            ) : null}
            {step === 4
              ? "Continue to publish"
              : isDemo
                ? "Continue"
                : "Save & continue"}
            <ArrowRight className="size-4" aria-hidden="true" />
          </Button>
        ) : null}
      </div>
    </div>
  );
}
