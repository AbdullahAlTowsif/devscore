"use client";

import { ArrowDown, ArrowUp, ClipboardList, Trash2 } from "lucide-react";
import type { ReactNode } from "react";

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
import { Input } from "@/components/ui/input";
import { formatAssessmentPoints } from "@/components/modules/assessments/assessment-formatters";
import type { AssessmentQuestionValidationResult } from "@/lib/validations/assessment";
import {
  MAX_ASSESSMENT_QUESTION_POINTS,
  MIN_ASSESSMENT_QUESTION_POINTS,
  type AssessmentQuestionDraft,
} from "@/types/assessment";

interface SelectedQuestionsProps {
  questions: AssessmentQuestionDraft[];
  validation: AssessmentQuestionValidationResult;
  totalPoints: number;
  disabled: boolean;
  headerAction?: ReactNode;
  onRemove: (problemId: string) => void;
  onMove: (problemId: string, direction: "up" | "down") => void;
  onChangePoints: (problemId: string, points: string) => void;
}

export function SelectedQuestions({
  questions,
  validation,
  totalPoints,
  disabled,
  headerAction,
  onRemove,
  onMove,
  onChangePoints,
}: SelectedQuestionsProps) {
  return (
    <Card>
      <CardHeader>
        <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
          <div className="space-y-1.5">
            <CardTitle>Selected questions</CardTitle>
            <CardDescription>
              Questions run in this order. Adjust points for each question; the
              total score is the sum of question points.
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {headerAction}
            <Badge variant="secondary" className="whitespace-nowrap">
              {questions.length}{" "}
              {questions.length === 1 ? "question" : "questions"} ·{" "}
              {formatAssessmentPoints(totalPoints)}
            </Badge>
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {validation.general.length > 0 ? (
          <div
            role="alert"
            className="space-y-1 rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive"
          >
            {validation.general.map((message) => (
              <p key={message}>{message}</p>
            ))}
          </div>
        ) : null}

        {questions.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-lg border border-dashed px-4 py-8 text-center">
            <ClipboardList
              className="mb-2 size-7 text-muted-foreground"
              aria-hidden="true"
            />
            <p className="text-sm font-medium">No questions selected yet</p>
            <p className="mt-1 max-w-md text-sm text-muted-foreground">
              Add problems from your problem bank below. You can save the draft
              now and finish choosing questions later.
            </p>
          </div>
        ) : (
          <ol className="space-y-2">
            {questions.map((question, index) => {
              const pointsError = validation.byProblemId[question.problem_id];
              const pointsInputId = `selected-question-points-${question.problem_id}`;
              return (
                <li
                  key={question.problem_id}
                  className="rounded-lg border p-3 sm:p-4"
                >
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                    <div className="flex min-w-0 flex-1 gap-3">
                      <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full bg-muted text-xs font-semibold">
                        {index + 1}
                      </span>
                      <div className="min-w-0 space-y-1.5">
                        <div className="flex flex-wrap items-center gap-2">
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
                          <span className="text-xs text-muted-foreground">
                            Problem default:{" "}
                            {formatAssessmentPoints(question.problem_points)}
                          </span>
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-end gap-2 sm:flex-nowrap">
                      <div className="w-28 space-y-1">
                        <label
                          htmlFor={pointsInputId}
                          className="block text-xs font-medium text-muted-foreground"
                        >
                          Points
                        </label>
                        <Input
                          id={pointsInputId}
                          type="number"
                          inputMode="numeric"
                          min={MIN_ASSESSMENT_QUESTION_POINTS}
                          max={MAX_ASSESSMENT_QUESTION_POINTS}
                          step={1}
                          value={question.points}
                          disabled={disabled}
                          aria-invalid={Boolean(pointsError)}
                          aria-describedby={
                            pointsError ? `${pointsInputId}-error` : undefined
                          }
                          onChange={(event) =>
                            onChangePoints(
                              question.problem_id,
                              event.target.value
                            )
                          }
                        />
                      </div>
                      <div className="flex items-center gap-1">
                        <Button
                          type="button"
                          variant="outline"
                          size="icon"
                          aria-label={`Move ${question.title} up`}
                          disabled={disabled || index === 0}
                          onClick={() => onMove(question.problem_id, "up")}
                        >
                          <ArrowUp className="size-4" aria-hidden="true" />
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          size="icon"
                          aria-label={`Move ${question.title} down`}
                          disabled={disabled || index === questions.length - 1}
                          onClick={() => onMove(question.problem_id, "down")}
                        >
                          <ArrowDown className="size-4" aria-hidden="true" />
                        </Button>
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          className="text-destructive hover:text-destructive"
                          aria-label={`Remove ${question.title}`}
                          disabled={disabled}
                          onClick={() => onRemove(question.problem_id)}
                        >
                          <Trash2 className="size-4" aria-hidden="true" />
                        </Button>
                      </div>
                    </div>
                  </div>
                  {pointsError ? (
                    <p
                      id={`${pointsInputId}-error`}
                      role="alert"
                      className="mt-2 text-sm text-destructive sm:pl-10"
                    >
                      {pointsError}
                    </p>
                  ) : null}
                </li>
              );
            })}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}
