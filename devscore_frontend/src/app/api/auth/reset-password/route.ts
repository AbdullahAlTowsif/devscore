import type { NextRequest } from "next/server";

import { clearAuthCookies } from "@/lib/auth";
import {
  authEnvelopeResponse,
  callDjangoAuth,
  errorEnvelope,
  isAllowedOrigin,
} from "@/lib/bff";

export async function POST(request: NextRequest) {
  if (!isAllowedOrigin(request)) {
    return errorEnvelope("Origin not allowed.", 403);
  }

  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    return errorEnvelope("Invalid JSON body.", 400);
  }

  const result = await callDjangoAuth<Record<string, never>>(
    "/auth/reset-password",
    payload,
    undefined,
    request
  );
  if (result.ok && result.envelope?.success) {
    await clearAuthCookies();
  }
  return authEnvelopeResponse(result, "Could not reset password.");
}
