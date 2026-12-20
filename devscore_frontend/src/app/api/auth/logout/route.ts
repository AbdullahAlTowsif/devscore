import { NextResponse, type NextRequest } from "next/server";

import { clearAuthCookies, getAccessToken, getRefreshToken } from "@/lib/auth";
import { callDjangoAuth, errorEnvelope, isAllowedOrigin } from "@/lib/bff";
import { refreshTokensSingleFlight } from "@/lib/refresh";

export async function POST(request: NextRequest) {
  if (!isAllowedOrigin(request)) {
    return errorEnvelope("Origin not allowed.", 403);
  }

  const [access, refresh] = await Promise.all([
    getAccessToken(),
    getRefreshToken(),
  ]);

  if (refresh && access) {
    const result = await callDjangoAuth(
      "/auth/logout",
      { refresh },
      access,
      request
    );
    if (!result.ok && result.status === 401) {
      // The access token may be expired: rotate the refresh token once and
      // blacklist the newly issued one so no session survives logout.
      const tokens = await refreshTokensSingleFlight(refresh);
      if (tokens) {
        await callDjangoAuth(
          "/auth/logout",
          { refresh: tokens.refresh },
          tokens.access,
          request
        );
      }
    }
  } else if (refresh) {
    const tokens = await refreshTokensSingleFlight(refresh);
    if (tokens) {
      await callDjangoAuth(
        "/auth/logout",
        { refresh: tokens.refresh },
        tokens.access,
        request
      );
    }
  }

  await clearAuthCookies();
  return NextResponse.json({
    success: true,
    message: "Logged out successfully.",
    data: {},
  });
}
