import { ACCESS_TOKEN_COOKIE } from "@/lib/auth";
import type { ApiEnvelope, ApiFieldError } from "@/types/api";

const API_URL = process.env.API_URL ?? "http://localhost:8000";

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

async function readEnvelope<T>(response: Response): Promise<ApiEnvelope<T> | null> {
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json")) {
    return null;
  }
  return (await response.json()) as ApiEnvelope<T>;
}

/**
 * Server-side fetch wrapper used by Server Components and route handlers.
 * Reads the access token from the httpOnly cookie and forwards it as a Bearer token.
 */
export async function serverFetch<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  const { cookies } = await import("next/headers");
  const cookieStore = await cookies();
  const token = cookieStore.get(ACCESS_TOKEN_COOKIE)?.value;
  const headers = new Headers(init.headers);

  headers.set("Accept", "application/json");
  if (typeof init.body === "string" && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (process.env.BFF_SHARED_SECRET) {
    headers.set("X-BFF-Secret", process.env.BFF_SHARED_SECRET);
  }

  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const response = await fetch(`${API_URL}/api/v1${normalizedPath}`, {
    ...init,
    headers,
    cache: init.cache ?? "no-store",
  });

  const envelope = await readEnvelope<T>(response);

  if (!response.ok || envelope === null || envelope.success === false) {
    const message = envelope?.message ?? `Request failed with status ${response.status}`;
    const errors = envelope && envelope.success === false ? envelope.errors : [];
    throw new ApiError(message, response.status, errors);
  }

  return envelope.data;
}
