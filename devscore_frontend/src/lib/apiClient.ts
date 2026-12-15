import { ApiError } from "@/lib/serverFetch";
import type { ApiEnvelope, ApiFieldError } from "@/types/api";

/**
 * Browser-side fetch wrapper. Requests go through the Next.js BFF at /api/*,
 * which attaches the httpOnly JWT cookie. Never call Django directly.
 */
export async function apiClient<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  const headers = new Headers(init.headers);

  headers.set("Accept", "application/json");
  if (typeof init.body === "string" && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const response = await fetch(`/api${normalizedPath}`, {
    ...init,
    headers,
    credentials: "include",
  });

  let envelope: ApiEnvelope<T> | null = null;
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    envelope = (await response.json()) as ApiEnvelope<T>;
  }

  if (!response.ok || envelope === null || envelope.success === false) {
    const message = envelope?.message ?? `Request failed with status ${response.status}`;
    const errors: ApiFieldError[] =
      envelope && envelope.success === false ? envelope.errors : [];
    throw new ApiError(message, response.status, errors);
  }

  return envelope.data;
}
