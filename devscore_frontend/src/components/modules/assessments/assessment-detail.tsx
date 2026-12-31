"use client";

import { useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Archive,
  CheckCircle2,
  ClipboardList,
  Copy,
  Pencil,
  Send,
  Trash2,
  XCircle,
} from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { toast } from "sonner";

import {
  formatAssessmentDateTime,
  formatAssessmentDuration,
  formatAssessmentPoints,
  formatAssessmentStatusLabel,
} from "@/components/modules/assessments/assessment-formatters";
import {
  DifficultyBadge,
  ProblemTypeBadge,
} from "@/components/modules/problems/problem-type-badge";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { EmptyState } from "@/components/shared/empty-state";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { apiClient } from "@/lib/apiClient";
import { ApiError } from "@/lib/errors";
import type {
  AssessmentDetail as AssessmentDetailData,
  AssessmentQuestionItem,
} from "@/types/assessment";
import { LANGUAGES } from "@/types/problem";

type ConfirmAction = "publish" | "close" | "archive" | "duplicate" | "delete";

interface AssessmentDetailProps {
  assessment: AssessmentDetailData;
  isDemo: boolean;
}

function MetaItem({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div className="space-y-0.5">
      <dt className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
        {label}
      </dt>
      <dd className="text-sm font-medium">{children}</dd>
    </div>
  );
}

function languageLabel(language: string): string {
  return (
    LANGUAGES.find((item) => item.value === language)?.label ??
    language.toUpperCase()
  );
}

function QuestionCard({
  question,
  index,
}: {
  question: AssessmentQuestionItem;
  index: number;
}) {
  const problem = question.problem;
  const isSnapshot = question.source === "snapshot";
  const starterEntries = Object.entries(problem.starter_code ?? {});

  return (
    <Card>
      <CardHeader className="space-y-3">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0 space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <CardTitle className="text-base">
                {index + 1}. {problem.title}
              </CardTitle>
              <ProblemTypeBadge type={problem.type} />
              <DifficultyBadge difficulty={problem.difficulty} />
              <Badge variant="secondary">
                {formatAssessmentPoints(question.points)}
              </Badge>
            </div>
            {problem.tags.length > 0 ? (
              <div className="flex flex-wrap gap-1">
                {problem.tags.map((tag) => (
                  <Badge key={tag.id} variant="secondary">
                    {tag.name}
                  </Badge>
                ))}
              </div>
            ) : null}
          </div>
          <Badge variant={isSnapshot ? "info" : "outline"}>
            {isSnapshot ? "Snapshot" : "Live content"}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-1.5">
          <h3 className="text-sm font-semibold">Statement</h3>
          <p className="whitespace-pre-wrap text-sm leading-relaxed">
            {problem.statement}
          </p>
        </div>

        {problem.images.length > 0 ? (
          <div className="grid gap-3 sm:grid-cols-2">
            {problem.images.map((image, imageIndex) => (
              <Image
                key={`${image.url}-${imageIndex}`}
                src={image.url}
                alt={`${problem.title} illustration ${imageIndex + 1}`}
                width={1024}
                height={576}
                className="h-auto max-h-80 w-auto rounded-md border object-contain"
              />
            ))}
          </div>
        ) : null}

        {problem.constraints ? (
          <div className="space-y-1.5">
            <h3 className="text-sm font-semibold">Constraints</h3>
            <p className="whitespace-pre-wrap rounded-md bg-muted/50 p-3 text-sm">
              {problem.constraints}
            </p>
          </div>
        ) : null}

        {problem.type === "coding" ? (
          <>
            <div className="flex flex-wrap gap-2 text-xs">
              <Badge variant="outline">
                Time limit: {problem.time_limit_ms} ms
              </Badge>
              <Badge variant="outline">
                Memory limit: {problem.memory_limit_mb} MB
              </Badge>
              <Badge variant="outline">
                Languages:{" "}
                {problem.allowed_languages.length > 0
                  ? problem.allowed_languages.map(languageLabel).join(", ")
                  : "—"}
              </Badge>
            </div>

            {starterEntries.length > 0 ? (
              <details className="rounded-md border p-3">
                <summary className="cursor-pointer text-sm font-semibold">
                  Starter code
                </summary>
                <div className="mt-3 space-y-3">
                  {starterEntries.map(([language, code]) => (
                    <div key={language}>
                      <p className="mb-1 text-xs font-medium text-muted-foreground">
                        {languageLabel(language)}
                      </p>
                      <pre className="overflow-x-auto rounded-md bg-muted p-3 text-xs">
                        <code>{code}</code>
                      </pre>
                    </div>
                  ))}
                </div>
              </details>
            ) : null}

            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold">
                  Test cases ({problem.test_case_count})
                </h3>
                <span className="text-xs text-muted-foreground">
                  {problem.sample_test_case_count} sample ·{" "}
                  {problem.hidden_test_case_count} hidden
                </span>
              </div>
              {problem.test_cases.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No test cases recorded.
                </p>
              ) : (
                <ul className="space-y-2">
                  {problem.test_cases.map((testCase, testCaseIndex) => (
                    <li
                      key={`${testCaseIndex}-${testCase.is_sample ? "sample" : "hidden"}`}
                      className="rounded-md border p-3"
                    >
                      <div className="mb-2 flex flex-wrap items-center gap-2">
                        <Badge
                          variant={testCase.is_sample ? "info" : "outline"}
                        >
                          {testCase.is_sample ? "Sample" : "Hidden"}
                        </Badge>
                        <span className="text-xs text-muted-foreground">
                          Weight {testCase.weight}
                        </span>
                      </div>
                      <div className="grid gap-3 sm:grid-cols-2">
                        <div>
                          <p className="mb-1 text-xs font-medium text-muted-foreground">
                            Input
                          </p>
                          <pre className="overflow-x-auto whitespace-pre-wrap rounded-md bg-muted p-2 font-mono text-xs">
                            {testCase.input || "(empty)"}
                          </pre>
                        </div>
                        <div>
                          <p className="mb-1 text-xs font-medium text-muted-foreground">
                            Expected output
                          </p>
                          <pre className="overflow-x-auto whitespace-pre-wrap rounded-md bg-muted p-2 font-mono text-xs">
                            {testCase.expected_output}
                          </pre>
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </>
        ) : null}

        {problem.type === "mcq" ? (
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-semibold">
                Answer options ({problem.option_count})
              </h3>
              <Badge variant="outline">
                {problem.allow_multiple_answers
                  ? "Multiple answers allowed"
                  : "Single answer"}
              </Badge>
            </div>
            <ul className="space-y-2">
              {problem.options.map((option, optionIndex) => (
                <li
                  key={`${option.id}-${optionIndex}`}
                  className={
                    option.is_correct
                      ? "flex items-start gap-2 rounded-md border border-success/50 bg-success/5 p-3 text-sm"
                      : "flex items-start gap-2 rounded-md border p-3 text-sm"
                  }
                >
                  <span className="font-medium text-muted-foreground">
                    {String.fromCharCode(65 + optionIndex)}.
                  </span>
                  <span className="flex-1 whitespace-pre-wrap">
                    {option.text}
                  </span>
                  {option.is_correct ? (
                    <span className="flex items-center gap-1 whitespace-nowrap text-xs font-medium text-success">
                      <CheckCircle2
                        className="size-3.5"
                        aria-hidden="true"
                      />
                      Correct
                    </span>
                  ) : null}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

function confirmCopy(current: AssessmentDetailData, action: ConfirmAction) {
  switch (action) {
    case "publish":
      return {
        title: "Publish assessment?",
        description: `Publish "${current.title}"? Publishing locks the assessment details and questions and captures a snapshot of every problem's current content.`,
        confirmLabel: "Publish assessment",
        variant: "default" as const,
      };
    case "close":
      return {
        title: "Close assessment?",
        description: `Close "${current.title}"? Closing stops new invitations and attempts; attempts in progress can still finish.`,
        confirmLabel: "Close assessment",
        variant: "default" as const,
      };
    case "archive":
      return {
        title: "Archive assessment?",
        description: `Archive "${current.title}"? Archiving is terminal. You can duplicate it into a new draft if needed.`,
        confirmLabel: "Archive assessment",
        variant: "default" as const,
      };
    case "duplicate":
      return {
        title: "Duplicate assessment?",
        description: `Create a new draft copy of "${current.title}"? You can edit the copy before publishing it.`,
        confirmLabel: "Duplicate assessment",
        variant: "default" as const,
      };
    case "delete":
      return {
        title: "Delete draft?",
        description: `Delete the draft "${current.title}"? This removes it from your assessments.`,
        confirmLabel: "Delete draft",
        variant: "destructive" as const,
      };
  }
}

export function AssessmentDetail({
  assessment,
  isDemo,
}: AssessmentDetailProps) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [current, setCurrent] = useState(assessment);
  const [confirmAction, setConfirmAction] = useState<ConfirmAction | null>(null);
  const [pendingAction, setPendingAction] = useState<ConfirmAction | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionErrorList, setActionErrorList] = useState<string[]>([]);

  const [syncedAssessment, setSyncedAssessment] = useState(assessment);
  if (assessment !== syncedAssessment) {
    setSyncedAssessment(assessment);
    setCurrent(assessment);
  }

  const busy = pendingAction !== null;

  function clearActionErrors() {
    setActionError(null);
    setActionErrorList([]);
  }

  async function refreshCurrent() {
    try {
      const fresh = await apiClient<AssessmentDetailData>(
        `/assessments/${current.id}`
      );
      setCurrent(fresh);
    } catch {
      // The next navigation/refresh will surface any persistent issue.
    }
  }

  function handleMutationError(error: unknown, fallback: string) {
    if (error instanceof ApiError) {
      const messages = error.errors
        .map((item) => item.message)
        .filter(Boolean);
      const primary =
        error.message === "Validation failed"
          ? "The assessment could not be published because some checks failed."
          : error.message;
      setActionError(primary);
      setActionErrorList(messages.length > 0 ? messages : [error.message]);
      toast.error(
        error.message === "Validation failed"
          ? "Please fix the publish checklist issues."
          : error.message
      );
      if (error.status === 409) {
        void refreshCurrent();
      }
      if (error.status === 404) {
        router.push("/recruiter/assessments");
        router.refresh();
      }
    } else {
      setActionError(fallback);
      setActionErrorList([]);
      toast.error(fallback);
    }
  }

  async function handleAction(
    action: "publish" | "close" | "archive" | "duplicate"
  ) {
    setPendingAction(action);
    clearActionErrors();
    try {
      const updated = await apiClient<AssessmentDetailData>(
        `/assessments/${current.id}/${action}`,
        {
          method: "POST",
          body: JSON.stringify({}),
        }
      );
      if (action === "duplicate") {
        toast.success("Assessment duplicated.");
        setConfirmAction(null);
        await queryClient.invalidateQueries({ queryKey: ["assessments"] });
        router.push(`/recruiter/assessments/${updated.id}`);
        router.refresh();
        return;
      }
      setCurrent(updated);
      setConfirmAction(null);
      toast.success(
        action === "publish"
          ? "Assessment published."
          : action === "close"
            ? "Assessment closed."
            : "Assessment archived."
      );
      await queryClient.invalidateQueries({ queryKey: ["assessments"] });
      router.refresh();
    } catch (error) {
      setConfirmAction(null);
      handleMutationError(
        error,
        "Could not update the assessment. Please try again."
      );
    } finally {
      setPendingAction(null);
    }
  }

  async function handleDelete() {
    setPendingAction("delete");
    clearActionErrors();
    try {
      await apiClient<Record<string, never>>(`/assessments/${current.id}`, {
        method: "DELETE",
      });
      setConfirmAction(null);
      toast.success("Assessment deleted.");
      await queryClient.invalidateQueries({ queryKey: ["assessments"] });
      router.push("/recruiter/assessments");
      router.refresh();
    } catch (error) {
      setConfirmAction(null);
      handleMutationError(
        error,
        "Could not delete the assessment. Please try again."
      );
    } finally {
      setPendingAction(null);
    }
  }

  async function handleConfirm() {
    if (!confirmAction || busy) {
      return;
    }
    if (confirmAction === "delete") {
      await handleDelete();
      return;
    }
    await handleAction(confirmAction);
  }

  const demoTitle = isDemo ? "Demo accounts are read-only" : undefined;
  const actionDisabled = isDemo || busy;

  const confirm = confirmAction ? confirmCopy(current, confirmAction) : null;

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <Link
          href="/recruiter/assessments"
          className="text-sm text-muted-foreground hover:text-foreground hover:underline"
        >
          ← Back to assessments
        </Link>
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-semibold tracking-tight">
                {current.title}
              </h1>
              <StatusBadge
                status={current.status}
                label={formatAssessmentStatusLabel(current.status)}
              />
            </div>
            <p className="text-sm text-muted-foreground">
              Created {formatAssessmentDateTime(current.created_at)} · Updated{" "}
              {formatAssessmentDateTime(current.updated_at)}
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            {current.status === "draft" ? (
              <>
                {isDemo ? (
                  <Button
                    type="button"
                    variant="outline"
                    disabled
                    title={demoTitle}
                  >
                    <Pencil className="size-4" aria-hidden="true" />
                    Edit draft
                  </Button>
                ) : (
                  <Button asChild variant="outline">
                    <Link
                      href={`/recruiter/assessments/new?id=${current.id}`}
                    >
                      <Pencil className="size-4" aria-hidden="true" />
                      Edit draft
                    </Link>
                  </Button>
                )}
                <Button
                  type="button"
                  disabled={actionDisabled}
                  title={demoTitle}
                  onClick={() => setConfirmAction("publish")}
                >
                  <Send className="size-4" aria-hidden="true" />
                  Publish
                </Button>
              </>
            ) : null}

            {current.status === "published" ? (
              <Button
                type="button"
                disabled={actionDisabled}
                title={demoTitle}
                onClick={() => setConfirmAction("close")}
              >
                <XCircle className="size-4" aria-hidden="true" />
                Close
              </Button>
            ) : null}

            {current.status === "closed" ? (
              <Button
                type="button"
                disabled={actionDisabled}
                title={demoTitle}
                onClick={() => setConfirmAction("archive")}
              >
                <Archive className="size-4" aria-hidden="true" />
                Archive
              </Button>
            ) : null}

            <Button
              type="button"
              variant="outline"
              disabled={actionDisabled}
              title={demoTitle}
              onClick={() => setConfirmAction("duplicate")}
            >
              <Copy className="size-4" aria-hidden="true" />
              Duplicate
            </Button>

            {current.status === "draft" ? (
              <Button
                type="button"
                variant="outline"
                className="text-destructive hover:text-destructive"
                disabled={actionDisabled}
                title={demoTitle}
                onClick={() => setConfirmAction("delete")}
              >
                <Trash2 className="size-4" aria-hidden="true" />
                Delete
              </Button>
            ) : null}
          </div>
        </div>
      </div>

      {actionError ? (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm"
        >
          <AlertTriangle
            className="mt-0.5 size-4 shrink-0 text-destructive"
            aria-hidden="true"
          />
          <div className="min-w-0 space-y-1">
            <p className="font-medium">{actionError}</p>
            {actionErrorList.length > 1 ? (
              <ul className="list-disc space-y-1 pl-5 text-muted-foreground">
                {actionErrorList.map((message, index) => (
                  <li key={`${index}-${message}`}>{message}</li>
                ))}
              </ul>
            ) : actionErrorList.length === 1 &&
              actionErrorList[0] !== actionError ? (
              <p className="text-muted-foreground">{actionErrorList[0]}</p>
            ) : null}
          </div>
        </div>
      ) : null}

      <Card>
        <CardContent className="grid gap-4 p-4 sm:grid-cols-2 lg:grid-cols-4">
          <MetaItem label="Questions">{current.question_count}</MetaItem>
          <MetaItem label="Total score">
            {formatAssessmentPoints(current.total_points)}
          </MetaItem>
          <MetaItem label="Pass mark">{current.pass_mark}</MetaItem>
          <MetaItem label="Duration">
            {formatAssessmentDuration(current.duration_minutes)}
          </MetaItem>
          <MetaItem label="Shuffle questions">
            {current.shuffle_questions ? "Yes" : "No"}
          </MetaItem>
          <MetaItem label="Shuffle options">
            {current.shuffle_options ? "Yes" : "No"}
          </MetaItem>
          <MetaItem label="Published">
            {formatAssessmentDateTime(current.published_at)}
          </MetaItem>
          <MetaItem label="Closed">
            {formatAssessmentDateTime(current.closed_at)}
          </MetaItem>
          {current.archived_at ? (
            <MetaItem label="Archived">
              {formatAssessmentDateTime(current.archived_at)}
            </MetaItem>
          ) : null}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Instructions</CardTitle>
          <CardDescription>
            Shown to candidates before they begin the assessment.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {current.instructions.trim() ? (
            <p className="whitespace-pre-wrap text-sm leading-relaxed">
              {current.instructions}
            </p>
          ) : (
            <p className="text-sm text-muted-foreground">
              No instructions provided.
            </p>
          )}
        </CardContent>
      </Card>

      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">
            Questions ({current.questions.length})
          </h2>
          <p className="text-sm text-muted-foreground">
            Total score: {formatAssessmentPoints(current.total_points)} · Pass
            mark: {current.pass_mark}
          </p>
        </div>

        {current.questions.length === 0 ? (
          <EmptyState
            title="No questions yet"
            description="Edit the draft to add problems from your problem bank."
            icon={<ClipboardList className="size-8" aria-hidden="true" />}
            action={
              current.status === "draft" && !isDemo ? (
                <Button asChild>
                  <Link href={`/recruiter/assessments/new?id=${current.id}`}>
                    Edit draft
                  </Link>
                </Button>
              ) : undefined
            }
          />
        ) : (
          <div className="space-y-4">
            {[...current.questions]
              .sort((first, second) => first.order - second.order)
              .map((question, index) => (
                <QuestionCard
                  key={question.id}
                  question={question}
                  index={index}
                />
              ))}
          </div>
        )}
      </section>

      <ConfirmDialog
        open={confirmAction !== null}
        onOpenChange={(open) => {
          if (!open && !busy) {
            setConfirmAction(null);
          }
        }}
        title={confirm?.title ?? ""}
        description={confirm?.description ?? ""}
        confirmLabel={confirm?.confirmLabel}
        variant={confirm?.variant}
        isPending={busy}
        onConfirm={handleConfirm}
      />
    </div>
  );
}
