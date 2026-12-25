import { Code2, ListChecks, PenLine } from "lucide-react";
import type { ComponentType } from "react";

import { Badge, type BadgeProps } from "@/components/ui/badge";
import {
  DIFFICULTIES,
  PROBLEM_TYPES,
  type Difficulty,
  type ProblemType,
} from "@/types/problem";

const TYPE_VARIANT: Record<ProblemType, NonNullable<BadgeProps["variant"]>> = {
  coding: "info",
  mcq: "secondary",
  written: "outline",
};

const TYPE_ICON: Record<ProblemType, ComponentType<{ className?: string }>> = {
  coding: Code2,
  mcq: ListChecks,
  written: PenLine,
};

const DIFFICULTY_VARIANT: Record<
  Difficulty,
  NonNullable<BadgeProps["variant"]>
> = {
  easy: "success",
  medium: "warning",
  hard: "destructive",
};

export function ProblemTypeBadge({ type }: { type: ProblemType }) {
  const meta = PROBLEM_TYPES.find((item) => item.value === type);
  const Icon = TYPE_ICON[type];
  return (
    <Badge variant={TYPE_VARIANT[type]} className="gap-1">
      <Icon className="size-3" aria-hidden="true" />
      {meta?.label ?? type}
    </Badge>
  );
}

export function DifficultyBadge({ difficulty }: { difficulty: Difficulty }) {
  const meta = DIFFICULTIES.find((item) => item.value === difficulty);
  return (
    <Badge variant={DIFFICULTY_VARIANT[difficulty]}>
      {meta?.label ?? difficulty}
    </Badge>
  );
}
