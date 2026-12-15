import type { ReactNode } from "react";

import { Badge, type BadgeProps } from "@/components/ui/badge";

const TONE_BY_STATUS: Record<string, NonNullable<BadgeProps["variant"]>> = {
  draft: "secondary",
  pending: "warning",
  pending_review: "warning",
  queued: "secondary",
  running: "info",
  evaluating: "info",
  in_progress: "info",
  published: "success",
  paid: "success",
  accepted: "success",
  evaluated: "success",
  active: "success",
  result_published: "success",
  submitted: "info",
  auto_submitted: "info",
  closed: "outline",
  archived: "outline",
  expired: "outline",
  revoked: "destructive",
  declined: "destructive",
  failed: "destructive",
  cancelled: "destructive",
  wrong_answer: "destructive",
  runtime_error: "destructive",
  compile_error: "destructive",
  judge_error: "destructive",
  suspended: "destructive",
};

interface StatusBadgeProps {
  status: string;
  label?: ReactNode;
  className?: string;
}

export function StatusBadge({ status, label, className }: StatusBadgeProps) {
  const normalized = status.toLowerCase().replaceAll(" ", "_");
  return (
    <Badge variant={TONE_BY_STATUS[normalized] ?? "secondary"} className={className}>
      {label ?? status.replaceAll("_", " ")}
    </Badge>
  );
}
