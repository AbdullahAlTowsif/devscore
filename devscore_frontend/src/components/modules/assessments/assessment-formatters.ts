import {
  ASSESSMENT_STATUSES,
  type AssessmentStatus,
} from "@/types/assessment";

const DATE_FORMATTER = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  year: "numeric",
  timeZone: "UTC",
});

const DATE_TIME_FORMATTER = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  year: "numeric",
  hour: "numeric",
  minute: "2-digit",
  timeZone: "UTC",
  timeZoneName: "short",
});

export function formatAssessmentDate(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : DATE_FORMATTER.format(date);
}

export function formatAssessmentDateTime(
  value: string | null | undefined
): string {
  if (!value) {
    return "—";
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : DATE_TIME_FORMATTER.format(date);
}

export function formatAssessmentStatusLabel(status: string): string {
  return (
    ASSESSMENT_STATUSES.find((item) => item.value === status)?.label ??
    status.replaceAll("_", " ")
  );
}

export function formatAssessmentDuration(minutes: number): string {
  return `${minutes} ${minutes === 1 ? "minute" : "minutes"}`;
}

export function formatAssessmentPoints(points: number): string {
  return `${points} ${points === 1 ? "pt" : "pts"}`;
}

export function formatAssessmentStatus(status: AssessmentStatus): string {
  return formatAssessmentStatusLabel(status);
}
