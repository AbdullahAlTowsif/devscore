import type { ApiFieldError } from "@/types/api";

export class ApiError extends Error {
  readonly status: number;
  readonly errors: ApiFieldError[];

  constructor(message: string, status: number, errors: ApiFieldError[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.errors = errors;
  }
}

/** Reduce backend field errors to the first message per field for forms. */
export function mapApiErrors(error: ApiError): Record<string, string> {
  const mapped: Record<string, string> = {};
  for (const fieldError of error.errors) {
    if (!mapped[fieldError.field]) {
      mapped[fieldError.field] = fieldError.message;
    }
  }
  return mapped;
}

/** Extract a readable message from @tanstack/react-form validation errors. */
export function firstValidationError(errors: unknown[]): string | null {
  const first = errors[0];
  if (!first) {
    return null;
  }
  if (typeof first === "string") {
    return first;
  }
  if (typeof first === "object" && first !== null && "message" in first) {
    return String((first as { message: unknown }).message);
  }
  return null;
}

export function isEmailUnverifiedError(error: unknown): boolean {
  if (!(error instanceof ApiError) || error.status !== 403) {
    return false;
  }
  const text = [error.message, ...error.errors.map((item) => item.message)]
    .join(" ")
    .toLowerCase();
  return text.includes("verify your email");
}
