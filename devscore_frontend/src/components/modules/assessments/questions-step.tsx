"use client";

import { ProblemPicker } from "@/components/modules/assessments/problem-picker";
import { SelectedQuestions } from "@/components/modules/assessments/selected-questions";
import type { AssessmentQuestionValidationResult } from "@/lib/validations/assessment";
import type { PaginatedData } from "@/types/api";
import type { AssessmentQuestionDraft } from "@/types/assessment";
import type { ProblemListItem } from "@/types/problem";

interface QuestionsStepProps {
  questions: AssessmentQuestionDraft[];
  validation: AssessmentQuestionValidationResult;
  totalPoints: number;
  disabled: boolean;
  initialProblems: PaginatedData<ProblemListItem>;
  onAddProblem: (problem: ProblemListItem) => void;
  onRemove: (problemId: string) => void;
  onMove: (problemId: string, direction: "up" | "down") => void;
  onChangePoints: (problemId: string, points: string) => void;
}

export function QuestionsStep({
  questions,
  validation,
  totalPoints,
  disabled,
  initialProblems,
  onAddProblem,
  onRemove,
  onMove,
  onChangePoints,
}: QuestionsStepProps) {
  return (
    <div className="space-y-6">
      <SelectedQuestions
        questions={questions}
        validation={validation}
        totalPoints={totalPoints}
        disabled={disabled}
        onRemove={onRemove}
        onMove={onMove}
        onChangePoints={onChangePoints}
      />
      <ProblemPicker
        initialData={initialProblems}
        selectedProblemIds={questions.map((question) => question.problem_id)}
        disabled={disabled}
        onAdd={onAddProblem}
      />
    </div>
  );
}
