import { NextRequest } from "next/server";

import {
  authEnvelopeResponse,
  callDjangoAuth,
  errorEnvelope,
  isAllowedOrigin,
} from "@/lib/bff";
import type { RegisterResponse } from "@/types/auth";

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

  const result = await callDjangoAuth<RegisterResponse>(
    "/auth/register",
    payload,
    undefined,
    request
  );
  if (!result.ok || !result.envelope || !result.envelope.success) {
    return authEnvelopeResponse(result, "Registration failed.");
  }

  return authEnvelopeResponse(result, "Registration failed.");
}
