"use client";

import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  Pencil,
} from "lucide-react";

import {
  DifficultyBadge,
  ProblemTypeBadge,
} from "@/components/modules/problems/problem-type-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { formatAssessmentPoints } from "@/components/modules/assessments/assessment-formatters";
import type {
  AssessmentDetailsValues,
  AssessmentScoringValues,
} from "@/lib/validations/assessment";
import type { AssessmentQuestionDraft } from "@/types/assessment";

export function PublishIssuesList({ issues }: { issues: string[] }) {
  if (issues.length === 0) {
    return (
      <div
        role="status"
        className="flex items-start gap-2 rounded-lg border border-success/40 bg-success/10 p-3 text-sm"
      >
        <CheckCircle2
          className="mt-0.5 size-4 shrink-0 text-success"
          aria-hidden="true"
        />
        <div>
          <p className="font-medium">Ready to publish</p>
          <p className="text-muted-foreground">
            All publish checks pass. Publishing will lock the assessment and
            capture a snapshot of every question.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div
      role="alert"
      className="rounded-lg border border-warning/50 bg-warning/10 p-3 text-sm"
    >
      <div className="flex items-start gap-2">
        <AlertTriangle
          className="mt-0.5 size-4 shrink-0 text-warning"
          aria-hidden="true"
        />
        <div className="space-y-1">
          <p className="font-medium">Resolve these issues before publishing</p>
          <ul className="list-disc space-y-1 pl-5 text-muted-foreground">
            {issues.map((issue, index) => (
              <li key={`${index}-${issue}`}>{issue}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

interface ReviewStepProps {
  details: AssessmentDetailsValues;
  scoring: AssessmentScoringValues;
  questions: AssessmentQuestionDraft[];
  totalPoints: number;
  issues: string[];
  onEditStep: (step: number) => void;
}

export function ReviewStep({
  details,
  scoring,
  questions,
  totalPoints,
  issues,
  onEditStep,
}: ReviewStepProps) {
  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Review your assessment</CardTitle>
          <CardDescription>
            Check every section before continuing to the publish step.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <section className="space-y-2 rounded-lg border p-4">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold">Details</h3>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => onEditStep(1)}
              >
                <Pencil className="size-4" aria-hidden="true" />
                Edit details
              </Button>
            </div>
            <dl className="grid gap-3 text-sm sm:grid-cols-2">
              <div>
                <dt className="text-muted-foreground">Title</dt>
                <dd className="font-medium">
                  {details.title.trim() || "Untitled assessment"}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Duration</dt>
                <dd className="font-medium">
                  {details.duration_minutes
                    ? `${details.duration_minutes} minutes`
                    : "Not set"}
                </dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-muted-foreground">Instructions</dt>
                <dd className="mt-1 whitespace-pre-wrap">
                  {details.instructions.trim() || "No instructions provided."}
                </dd>
              </div>
            </dl>
          </section>

          <section className="space-y-2 rounded-lg border p-4">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold">Scoring &amp; rules</h3>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => onEditStep(3)}
              >
                <Pencil className="size-4" aria-hidden="true" />
                Edit scoring
              </Button>
            </div>
            <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <dt className="text-muted-foreground">Total score</dt>
                <dd className="font-medium">
                  {formatAssessmentPoints(totalPoints)}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Pass mark</dt>
                <dd className="font-medium">
                  {scoring.pass_mark.trim() || "0"}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Shuffle questions</dt>
                <dd className="font-medium">
                  {scoring.shuffle_questions ? "Yes" : "No"}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Shuffle options</dt>
                <dd className="font-medium">
                  {scoring.shuffle_options ? "Yes" : "No"}
                </dd>
              </div>
            </dl>
          </section>

          <section className="space-y-3 rounded-lg border p-4">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold">
                Questions ({questions.length})
              </h3>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => onEditStep(2)}
              >
                <Pencil className="size-4" aria-hidden="true" />
                Edit questions
              </Button>
            </div>

            {questions.length === 0 ? (
              <div className="flex items-center gap-2 rounded-md border border-dashed p-4 text-sm text-muted-foreground">
                <ClipboardList className="size-5" aria-hidden="true" />
                No questions selected yet.
              </div>
            ) : (
              <ol className="space-y-2">
                {questions.map((question, index) => {
                  const points =
                    question.points.trim() === ""
                      ? "—"
                      : question.points.trim();
                  return (
                    <li
                      key={question.problem_id}
                      className="rounded-md border p-3"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0 space-y-1.5">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-xs font-medium text-muted-foreground">
                              {index + 1}.
                            </span>
                            <p className="font-medium">{question.title}</p>
                            {question.source ? (
                              <Badge
                                variant={
                                  question.source === "snapshot"
                                    ? "info"
                                    : "outline"
                                }
                              >
                                {question.source === "snapshot"
                                  ? "Snapshot"
                                  : "Live"}
                              </Badge>
                            ) : null}
                          </div>
                          <div className="flex flex-wrap items-center gap-2">
                            <ProblemTypeBadge type={question.type} />
                            <DifficultyBadge difficulty={question.difficulty} />
                          </div>
                        </div>
                        <Badge variant="secondary">
                          {points} {points === "1" ? "pt" : "pts"}
                        </Badge>
                      </div>
                      {question.problem?.statement ? (
                        <p className="mt-2 line-clamp-3 whitespace-pre-wrap text-xs text-muted-foreground">
                          {question.problem.statement}
                        </p>
                      ) : (
                        <p className="mt-2 text-xs text-muted-foreground">
                          Problem content will be captured at publish time.
                        </p>
                      )}
                    </li>
                  );
                })}
              </ol>
            )}
          </section>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Publish checklist</CardTitle>
          <CardDescription>
            The server runs the same checks when you publish.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <PublishIssuesList issues={issues} />
        </CardContent>
      </Card>
    </div>
  );
}
