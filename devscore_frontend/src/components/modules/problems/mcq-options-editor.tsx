"use client";

import { ArrowDown, ArrowUp, Plus, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { ProblemOptionFormValue } from "@/lib/validations/problem";
import {
  MAX_MCQ_OPTIONS,
  MAX_OPTION_TEXT_LENGTH,
  MIN_MCQ_OPTIONS,
} from "@/types/problem";

interface McqOptionsEditorProps {
  options: ProblemOptionFormValue[];
  allowMultipleAnswers: boolean;
  disabled?: boolean;
  error?: string | null;
  onChange: (options: ProblemOptionFormValue[]) => void;
}

export function McqOptionsEditor({
  options,
  allowMultipleAnswers,
  disabled = false,
  error,
  onChange,
}: McqOptionsEditorProps) {
  function updateOption(
    index: number,
    patch: Partial<ProblemOptionFormValue>
  ) {
    onChange(
      options.map((option, optionIndex) =>
        optionIndex === index ? { ...option, ...patch } : option
      )
    );
  }

  function selectSingleCorrect(index: number) {
    onChange(
      options.map((option, optionIndex) => ({
        ...option,
        is_correct: optionIndex === index,
      }))
    );
  }

  function toggleMultipleCorrect(index: number, checked: boolean) {
    updateOption(index, { is_correct: checked });
  }

  function addOption() {
    if (options.length >= MAX_MCQ_OPTIONS) {
      return;
    }
    onChange([...options, { text: "", is_correct: false }]);
  }

  function removeOption(index: number) {
    if (options.length <= MIN_MCQ_OPTIONS) {
      return;
    }
    onChange(options.filter((_, optionIndex) => optionIndex !== index));
  }

  function moveOption(index: number, targetIndex: number) {
    if (targetIndex < 0 || targetIndex >= options.length) {
      return;
    }
    const next = [...options];
    const [moved] = next.splice(index, 1);
    next.splice(targetIndex, 0, moved);
    onChange(next);
  }

  return (
    <div className="space-y-3">
      {options.map((option, index) => (
        <div key={index} className="space-y-3 rounded-lg border p-3">
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor={`mcq-option-${index}-text`}>
              Option {index + 1}
            </Label>
            {!disabled ? (
              <div className="flex items-center gap-1">
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  className="size-8"
                  aria-label={`Move option ${index + 1} up`}
                  disabled={index === 0}
                  onClick={() => moveOption(index, index - 1)}
                >
                  <ArrowUp className="size-4" aria-hidden="true" />
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  className="size-8"
                  aria-label={`Move option ${index + 1} down`}
                  disabled={index === options.length - 1}
                  onClick={() => moveOption(index, index + 1)}
                >
                  <ArrowDown className="size-4" aria-hidden="true" />
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  className="size-8 text-destructive hover:text-destructive"
                  aria-label={`Remove option ${index + 1}`}
                  disabled={options.length <= MIN_MCQ_OPTIONS}
                  onClick={() => removeOption(index)}
                >
                  <Trash2 className="size-4" aria-hidden="true" />
                </Button>
              </div>
            ) : null}
          </div>

          <Input
            id={`mcq-option-${index}-text`}
            value={option.text}
            maxLength={MAX_OPTION_TEXT_LENGTH}
            disabled={disabled}
            placeholder={`Option ${index + 1} text`}
            onChange={(event) =>
              updateOption(index, { text: event.target.value })
            }
          />

          <label className="flex items-center gap-2 text-sm">
            <input
              type={allowMultipleAnswers ? "checkbox" : "radio"}
              name={
                allowMultipleAnswers
                  ? `mcq-correct-${index}`
                  : "mcq-correct-option"
              }
              className="size-4 accent-[var(--color-primary)]"
              checked={option.is_correct}
              disabled={disabled}
              onChange={(event) => {
                if (allowMultipleAnswers) {
                  toggleMultipleCorrect(index, event.target.checked);
                } else {
                  selectSingleCorrect(index);
                }
              }}
            />
            <span>Correct answer</span>
          </label>
        </div>
      ))}

      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}

      {!disabled ? (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={options.length >= MAX_MCQ_OPTIONS}
            onClick={addOption}
          >
            <Plus className="size-4" aria-hidden="true" />
            Add option
          </Button>
          <p className="text-xs text-muted-foreground">
            {options.length} of {MAX_MCQ_OPTIONS} options
          </p>
        </div>
      ) : null}
    </div>
  );
}
