"use client";

import { Plus, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import type { ProblemTestCaseFormValue } from "@/lib/validations/problem";
import {
  MAX_TEST_CASES,
  MAX_TEST_INPUT_LENGTH,
  MAX_TEST_OUTPUT_LENGTH,
  MAX_WEIGHT,
  MIN_WEIGHT,
} from "@/types/problem";

interface TestCasesEditorProps {
  testCases: ProblemTestCaseFormValue[];
  disabled?: boolean;
  error?: string | null;
  onChange: (testCases: ProblemTestCaseFormValue[]) => void;
}

const EMPTY_TEST_CASE: ProblemTestCaseFormValue = {
  input: "",
  expected_output: "",
  is_sample: false,
  weight: "1",
};

export function TestCasesEditor({
  testCases,
  disabled = false,
  error,
  onChange,
}: TestCasesEditorProps) {
  function updateTestCase(
    index: number,
    patch: Partial<ProblemTestCaseFormValue>
  ) {
    onChange(
      testCases.map((testCase, testCaseIndex) =>
        testCaseIndex === index ? { ...testCase, ...patch } : testCase
      )
    );
  }

  function addTestCase() {
    if (testCases.length >= MAX_TEST_CASES) {
      return;
    }
    onChange([...testCases, { ...EMPTY_TEST_CASE }]);
  }

  function removeTestCase(index: number) {
    onChange(
      testCases.filter((_, testCaseIndex) => testCaseIndex !== index)
    );
  }

  const sampleCount = testCases.filter((testCase) => testCase.is_sample).length;
  const hiddenCount = testCases.length - sampleCount;

  return (
    <div className="space-y-4">
      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}

      {testCases.length === 0 ? (
        <div className="rounded-lg border border-dashed px-4 py-6 text-center text-sm text-muted-foreground">
          No test cases yet. You can save a draft without test cases, but
          publishing an assessment later requires at least one sample and one
          hidden case for a coding problem.
        </div>
      ) : (
        <div className="space-y-3">
          {testCases.map((testCase, index) => (
            <div key={index} className="space-y-3 rounded-lg border p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-medium">Test case {index + 1}</p>
                {!disabled ? (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="text-destructive hover:text-destructive"
                    aria-label={`Remove test case ${index + 1}`}
                    onClick={() => removeTestCase(index)}
                  >
                    <Trash2 className="size-4" aria-hidden="true" />
                    Remove
                  </Button>
                ) : null}
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor={`test-case-${index}-visibility`}>
                    Visibility
                  </Label>
                  <Select
                    id={`test-case-${index}-visibility`}
                    value={testCase.is_sample ? "sample" : "hidden"}
                    disabled={disabled}
                    onChange={(event) =>
                      updateTestCase(index, {
                        is_sample: event.target.value === "sample",
                      })
                    }
                  >
                    <option value="sample">Sample (visible in Run)</option>
                    <option value="hidden">Hidden (judge only)</option>
                  </Select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor={`test-case-${index}-weight`}>Weight</Label>
                  <Input
                    id={`test-case-${index}-weight`}
                    type="number"
                    min={MIN_WEIGHT}
                    max={MAX_WEIGHT}
                    step={1}
                    value={testCase.weight}
                    disabled={disabled}
                    onChange={(event) =>
                      updateTestCase(index, { weight: event.target.value })
                    }
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor={`test-case-${index}-input`}>Input</Label>
                <Textarea
                  id={`test-case-${index}-input`}
                  rows={2}
                  value={testCase.input}
                  maxLength={MAX_TEST_INPUT_LENGTH}
                  disabled={disabled}
                  className="font-mono text-sm"
                  placeholder="Standard input passed to the program"
                  onChange={(event) =>
                    updateTestCase(index, { input: event.target.value })
                  }
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor={`test-case-${index}-expected`}>
                  Expected output
                </Label>
                <Textarea
                  id={`test-case-${index}-expected`}
                  rows={2}
                  value={testCase.expected_output}
                  maxLength={MAX_TEST_OUTPUT_LENGTH}
                  disabled={disabled}
                  className="font-mono text-sm"
                  placeholder="Expected standard output"
                  onChange={(event) =>
                    updateTestCase(index, {
                      expected_output: event.target.value,
                    })
                  }
                />
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2">
        {!disabled ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={testCases.length >= MAX_TEST_CASES}
            onClick={addTestCase}
          >
            <Plus className="size-4" aria-hidden="true" />
            Add test case
          </Button>
        ) : (
          <span />
        )}
        <p className="text-xs text-muted-foreground">
          {testCases.length} of {MAX_TEST_CASES} cases · {sampleCount} sample ·{" "}
          {hiddenCount} hidden
        </p>
      </div>
    </div>
  );
}
