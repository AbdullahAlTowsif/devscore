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
import { Textarea } from "@/components/ui/textarea";
import {
  MAX_ASSESSMENT_DURATION_MINUTES,
  MAX_ASSESSMENT_INSTRUCTIONS_LENGTH,
  MAX_ASSESSMENT_TITLE_LENGTH,
  MIN_ASSESSMENT_DURATION_MINUTES,
} from "@/types/assessment";
import type { AssessmentDetailsValues } from "@/lib/validations/assessment";

interface DetailsStepProps {
  values: AssessmentDetailsValues;
  errors: Record<string, string>;
  disabled: boolean;
  onChange: (values: AssessmentDetailsValues, changedField: string) => void;
}

export function DetailsStep({
  values,
  errors,
  disabled,
  onChange,
}: DetailsStepProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Assessment details</CardTitle>
        <CardDescription>
          Give the assessment a clear title and instructions. Candidates see
          the title, instructions and duration before they begin.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="space-y-1.5">
          <Label htmlFor="assessment-title">Title</Label>
          <Input
            id="assessment-title"
            value={values.title}
            maxLength={MAX_ASSESSMENT_TITLE_LENGTH}
            placeholder="e.g. Full-Stack Screening"
            disabled={disabled}
            aria-invalid={Boolean(errors.title)}
            aria-describedby={errors.title ? "assessment-title-error" : undefined}
            onChange={(event) =>
              onChange({ ...values, title: event.target.value }, "title")
            }
          />
          {errors.title ? (
            <p
              id="assessment-title-error"
              role="alert"
              className="text-sm text-destructive"
            >
              {errors.title}
            </p>
          ) : (
            <p className="text-xs text-muted-foreground">
              Up to {MAX_ASSESSMENT_TITLE_LENGTH} characters.
            </p>
          )}
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor="assessment-instructions">Instructions</Label>
            <span className="text-xs text-muted-foreground">
              {values.instructions.length.toLocaleString("en-US")} /{" "}
              {MAX_ASSESSMENT_INSTRUCTIONS_LENGTH.toLocaleString("en-US")}
            </span>
          </div>
          <Textarea
            id="assessment-instructions"
            value={values.instructions}
            rows={7}
            maxLength={MAX_ASSESSMENT_INSTRUCTIONS_LENGTH}
            placeholder="Explain the rules, timing and how answers are scored."
            disabled={disabled}
            aria-invalid={Boolean(errors.instructions)}
            aria-describedby={
              errors.instructions
                ? "assessment-instructions-error"
                : "assessment-instructions-hint"
            }
            onChange={(event) =>
              onChange(
                { ...values, instructions: event.target.value },
                "instructions"
              )
            }
          />
          {errors.instructions ? (
            <p
              id="assessment-instructions-error"
              role="alert"
              className="text-sm text-destructive"
            >
              {errors.instructions}
            </p>
          ) : (
            <p
              id="assessment-instructions-hint"
              className="text-xs text-muted-foreground"
            >
              Optional. Line breaks are preserved and displayed as plain text.
            </p>
          )}
        </div>

        <div className="max-w-xs space-y-1.5">
          <Label htmlFor="assessment-duration">Duration (minutes)</Label>
          <Input
            id="assessment-duration"
            type="number"
            inputMode="numeric"
            min={MIN_ASSESSMENT_DURATION_MINUTES}
            max={MAX_ASSESSMENT_DURATION_MINUTES}
            step={1}
            value={values.duration_minutes}
            disabled={disabled}
            aria-invalid={Boolean(errors.duration_minutes)}
            aria-describedby={
              errors.duration_minutes
                ? "assessment-duration-error"
                : "assessment-duration-hint"
            }
            onChange={(event) =>
              onChange(
                { ...values, duration_minutes: event.target.value },
                "duration_minutes"
              )
            }
          />
          {errors.duration_minutes ? (
            <p
              id="assessment-duration-error"
              role="alert"
              className="text-sm text-destructive"
            >
              {errors.duration_minutes}
            </p>
          ) : (
            <p
              id="assessment-duration-hint"
              className="text-xs text-muted-foreground"
            >
              Between {MIN_ASSESSMENT_DURATION_MINUTES} and{" "}
              {MAX_ASSESSMENT_DURATION_MINUTES} minutes.
            </p>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
