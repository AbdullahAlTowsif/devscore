import type { NextRequest } from "next/server";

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
    "/auth/resend-verification",
    payload,
    undefined,
    request
  );
  return authEnvelopeResponse(result, "Could not resend verification email.");
}
