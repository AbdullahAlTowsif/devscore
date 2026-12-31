"use client";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  formatAssessmentPoints,
} from "@/components/modules/assessments/assessment-formatters";
import type { AssessmentScoringValues } from "@/lib/validations/assessment";
import {
  MAX_ASSESSMENT_PASS_MARK,
  MIN_ASSESSMENT_PASS_MARK,
} from "@/types/assessment";

interface ScoringStepProps {
  values: AssessmentScoringValues;
  totalPoints: number;
  errors: Record<string, string>;
  disabled: boolean;
  onChange: (values: AssessmentScoringValues, changedField: string) => void;
}

export function ScoringStep({
  values,
  totalPoints,
  errors,
  disabled,
  onChange,
}: ScoringStepProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Scoring &amp; rules</CardTitle>
        <CardDescription>
          Set the score a candidate needs to pass and decide whether to shuffle
          questions and answer options.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="rounded-lg border bg-muted/30 p-4">
          <p className="text-sm text-muted-foreground">Total score</p>
          <p className="text-2xl font-semibold tracking-tight">
            {formatAssessmentPoints(totalPoints)}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Calculated from the points assigned to each selected question.
          </p>
        </div>

        <div className="max-w-xs space-y-1.5">
          <Label htmlFor="assessment-pass-mark">Pass mark</Label>
          <Input
            id="assessment-pass-mark"
            type="number"
            inputMode="numeric"
            min={MIN_ASSESSMENT_PASS_MARK}
            max={MAX_ASSESSMENT_PASS_MARK}
            step={1}
            value={values.pass_mark}
            disabled={disabled}
            aria-invalid={Boolean(errors.pass_mark)}
            aria-describedby={
              errors.pass_mark
                ? "assessment-pass-mark-error"
                : "assessment-pass-mark-hint"
            }
            onChange={(event) =>
              onChange(
                { ...values, pass_mark: event.target.value },
                "pass_mark"
              )
            }
          />
          {errors.pass_mark ? (
            <p
              id="assessment-pass-mark-error"
              role="alert"
              className="text-sm text-destructive"
            >
              {errors.pass_mark}
            </p>
          ) : totalPoints > 0 ? (
            <p
              id="assessment-pass-mark-hint"
              className="text-xs text-muted-foreground"
            >
              To publish, the pass mark must be between 1 and {totalPoints}.
            </p>
          ) : (
            <p
              id="assessment-pass-mark-hint"
              className="text-xs text-muted-foreground"
            >
              Add at least one question to see the maximum pass mark.
            </p>
          )}
        </div>

        <fieldset className="space-y-3">
          <legend className="text-sm font-medium">Shuffle rules</legend>
          <label className="flex cursor-pointer items-start gap-3 rounded-lg border p-3">
            <input
              type="checkbox"
              className="mt-0.5 size-4 rounded border-input accent-primary"
              checked={values.shuffle_questions}
              disabled={disabled}
              onChange={(event) =>
                onChange(
                  { ...values, shuffle_questions: event.target.checked },
                  "shuffle_questions"
                )
              }
            />
            <span className="space-y-0.5">
              <span className="block text-sm font-medium">
                Shuffle questions
              </span>
              <span className="block text-xs text-muted-foreground">
                Show questions in a different order for each candidate.
              </span>
            </span>
          </label>
          <label className="flex cursor-pointer items-start gap-3 rounded-lg border p-3">
            <input
              type="checkbox"
              className="mt-0.5 size-4 rounded border-input accent-primary"
              checked={values.shuffle_options}
              disabled={disabled}
              onChange={(event) =>
                onChange(
                  { ...values, shuffle_options: event.target.checked },
                  "shuffle_options"
                )
              }
            />
            <span className="space-y-0.5">
              <span className="block text-sm font-medium">
                Shuffle options
              </span>
              <span className="block text-xs text-muted-foreground">
                Shuffle multiple-choice options for each candidate.
              </span>
            </span>
          </label>
        </fieldset>
      </CardContent>
    </Card>
  );
}
