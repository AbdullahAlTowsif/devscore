import type { RefreshResponse } from "@/types/auth";
import type { ApiEnvelope } from "@/types/api";

const API_URL = process.env.API_URL ?? "http://localhost:8000";

export type TokenPair = RefreshResponse;

const inFlight = new Map<string, Promise<TokenPair | null>>();

async function requestRefresh(refresh: string): Promise<TokenPair | null> {
  try {
    const headers = new Headers({
      Accept: "application/json",
      "Content-Type": "application/json",
    });
    if (process.env.BFF_SHARED_SECRET) {
      headers.set("X-BFF-Secret", process.env.BFF_SHARED_SECRET);
    }
    const response = await fetch(`${API_URL}/api/v1/auth/refresh-token`, {
      method: "POST",
      headers,
      body: JSON.stringify({ refresh }),
      cache: "no-store",
    });
    const contentType = response.headers.get("content-type") ?? "";
    if (!response.ok || !contentType.includes("application/json")) {
      return null;
    }
    const envelope = (await response.json()) as ApiEnvelope<TokenPair>;
    if (!envelope.success) {
      return null;
    }
    return envelope.data;
  } catch {
    return null;
  }
}

/**
 * Rotate a refresh token once even if several requests arrive with the same
 * old token at the same time. SimpleJWT blacklists the old token after use,
 * so duplicate refresh calls would otherwise fail.
 */
export function refreshTokensSingleFlight(
  refresh: string
): Promise<TokenPair | null> {
  const existing = inFlight.get(refresh);
  if (existing) {
    return existing;
  }
  const promise = requestRefresh(refresh).finally(() => {
    inFlight.delete(refresh);
  });
  inFlight.set(refresh, promise);
  return promise;
}
