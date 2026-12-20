import { NextResponse, type NextRequest } from "next/server";

import type { ApiEnvelope, ApiFieldError } from "@/types/api";

export const API_URL = process.env.API_URL ?? "http://localhost:8000";

export function errorEnvelope(
  message: string,
  status: number,
  errors: ApiFieldError[] = []
): NextResponse {
  return NextResponse.json(
    { success: false, message, errors },
    { status }
  );
}

/**
 * Reject cross-site POSTs to BFF route handlers (CSRF defence in depth).
 * Requests without an Origin header (curl, server-to-server) are allowed.
 */
export function isAllowedOrigin(request: NextRequest): boolean {
  const origin = request.headers.get("origin");
  if (!origin) {
    return true;
  }
  const allowed = new Set<string>();
  allowed.add(request.nextUrl.origin);
  if (process.env.NEXT_PUBLIC_APP_URL) {
    allowed.add(process.env.NEXT_PUBLIC_APP_URL);
  }
  return allowed.has(origin);
}

export function bffHeaders(contentType?: string | null): Headers {
  const headers = new Headers({ Accept: "application/json" });
  if (contentType) {
    headers.set("Content-Type", contentType);
  }
  if (process.env.BFF_SHARED_SECRET) {
    headers.set("X-BFF-Secret", process.env.BFF_SHARED_SECRET);
  }
  return headers;
}

export function forwardForwardedFor(
  request: NextRequest,
  headers: Headers
): void {
  const forwardedFor =
    request.headers.get("x-forwarded-for") ?? request.headers.get("x-real-ip");
  if (forwardedFor) {
    headers.set("X-Forwarded-For", forwardedFor);
  }
}

export interface AuthCallResult<T> {
  ok: boolean;
  status: number;
  envelope: ApiEnvelope<T> | null;
}

export async function callDjangoAuth<T>(
  path: string,
  body: unknown,
  token?: string,
  request?: NextRequest
): Promise<AuthCallResult<T>> {
  const headers = bffHeaders("application/json");
  if (request) {
    forwardForwardedFor(request, headers);
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  try {
    const response = await fetch(`${API_URL}/api/v1${path}`, {
      method: "POST",
      headers,
      body: JSON.stringify(body),
      cache: "no-store",
    });
    const contentType = response.headers.get("content-type") ?? "";
    if (!contentType.includes("application/json")) {
      return { ok: false, status: 502, envelope: null };
    }
    const envelope = (await response.json()) as ApiEnvelope<T>;
    return {
      ok: response.ok && envelope.success,
      status: response.status,
      envelope,
    };
  } catch {
    return { ok: false, status: 503, envelope: null };
  }
}

/** Forward a Django auth envelope, or synthesize a gateway error if unavailable. */
export function authEnvelopeResponse<T>(
  result: AuthCallResult<T>,
  fallbackMessage: string
): NextResponse {
  if (result.envelope) {
    return NextResponse.json(result.envelope, { status: result.status });
  }
  return errorEnvelope(
    result.status === 503
      ? "Authentication service is unavailable."
      : fallbackMessage,
    result.status >= 500 ? result.status : 502
  );
}
