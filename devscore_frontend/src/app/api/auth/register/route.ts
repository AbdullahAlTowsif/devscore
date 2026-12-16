import { NextResponse, type NextRequest } from "next/server";

import { setAuthCookies } from "@/lib/auth";
import { callDjangoAuth, errorEnvelope, isAllowedOrigin } from "@/lib/bff";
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

  const result = await callDjangoAuth<AuthResponse>("/auth/register", payload);
  if (!result.ok || !result.envelope || !result.envelope.success) {
    if (result.envelope && !result.envelope.success) {
      return NextResponse.json(result.envelope, { status: result.status });
    }
    return errorEnvelope(
      result.status === 503
        ? "Authentication service is unavailable."
        : "Registration failed.",
      result.status >= 500 ? result.status : 502
    );
  }

  const { access, refresh, user } = result.envelope.data;
  await setAuthCookies({ access, refresh });
  return NextResponse.json(
    {
      success: true,
      message: "Account created successfully.",
      data: { user },
    },
    { status: 201 }
  );
}
