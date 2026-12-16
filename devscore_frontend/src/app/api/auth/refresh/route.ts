import { NextResponse, type NextRequest } from "next/server";

import { getRefreshToken, setAuthCookies } from "@/lib/auth";
import { errorEnvelope, isAllowedOrigin } from "@/lib/bff";
import { refreshTokensSingleFlight } from "@/lib/refresh";

export async function POST(request: NextRequest) {
  if (!isAllowedOrigin(request)) {
    return errorEnvelope("Origin not allowed.", 403);
  }

  const refresh = await getRefreshToken();
  if (!refresh) {
    return errorEnvelope("No refresh token.", 401, [
      { field: "refresh", message: "Not authenticated." },
    ]);
  }

  const tokens = await refreshTokensSingleFlight(refresh);
  if (!tokens) {
    return errorEnvelope("Session expired. Please log in again.", 401, [
      { field: "refresh", message: "Invalid or expired refresh token." },
    ]);
  }

  await setAuthCookies({ access: tokens.access, refresh: tokens.refresh });
  return NextResponse.json({
    success: true,
    message: "Token refreshed.",
    data: {},
  });
}
