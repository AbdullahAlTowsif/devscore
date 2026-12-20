import { NextResponse, type NextRequest } from "next/server";

import { getAccessToken, getRefreshToken, setAuthCookies } from "@/lib/auth";
import {
  authEnvelopeResponse,
  callDjangoAuth,
  errorEnvelope,
  isAllowedOrigin,
} from "@/lib/bff";
import { refreshTokensSingleFlight } from "@/lib/refresh";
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

  const [access, refresh] = await Promise.all([
    getAccessToken(),
    getRefreshToken(),
  ]);

  let result = await callDjangoAuth<AuthResponse>(
    "/auth/change-password",
    payload,
    access,
    request
  );

  if (result.status === 401 && refresh) {
    const tokens = await refreshTokensSingleFlight(refresh);
    if (tokens) {
      await setAuthCookies({ access: tokens.access, refresh: tokens.refresh });
      result = await callDjangoAuth<AuthResponse>(
        "/auth/change-password",
        payload,
        tokens.access,
        request
      );
    }
  }

  if (!result.ok || !result.envelope || !result.envelope.success) {
    return authEnvelopeResponse(result, "Password change failed.");
  }

  const {
    access: newAccess,
    refresh: newRefresh,
    user,
  } = result.envelope.data;
  await setAuthCookies({ access: newAccess, refresh: newRefresh });
  return NextResponse.json({
    success: true,
    message: "Password changed successfully.",
    data: { user },
  });
}
