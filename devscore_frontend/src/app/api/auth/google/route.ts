import { NextResponse, type NextRequest } from "next/server";

import { setAuthCookies } from "@/lib/auth";
import {
  authEnvelopeResponse,
  callDjangoAuth,
  errorEnvelope,
  isAllowedOrigin,
} from "@/lib/bff";
import type { AuthResponse } from "@/types/auth";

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

  const result = await callDjangoAuth<AuthResponse>(
    "/auth/google",
    payload,
    undefined,
    request
  );
  if (!result.ok || !result.envelope || !result.envelope.success) {
    return authEnvelopeResponse(result, "Google login failed.");
  }

  const { access, refresh, user } = result.envelope.data;
  await setAuthCookies({ access, refresh });
  return NextResponse.json({
    success: true,
    message: "Logged in with Google.",
    data: { user },
  });
}
