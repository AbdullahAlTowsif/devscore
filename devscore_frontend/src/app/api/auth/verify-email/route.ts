import type { NextRequest } from "next/server";

import {
  authEnvelopeResponse,
  callDjangoAuth,
  errorEnvelope,
  isAllowedOrigin,
} from "@/lib/bff";
import type { SessionResponse } from "@/types/auth";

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

  const result = await callDjangoAuth<SessionResponse>(
    "/auth/verify-email",
    payload,
    undefined,
    request
  );
  return authEnvelopeResponse(result, "Email verification failed.");
}
