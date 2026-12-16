import { NextResponse, type NextRequest } from "next/server";

import { clearAuthCookies, getAccessToken, getRefreshToken } from "@/lib/auth";
import { callDjangoAuth, errorEnvelope, isAllowedOrigin } from "@/lib/bff";

export async function POST(request: NextRequest) {
  if (!isAllowedOrigin(request)) {
    return errorEnvelope("Origin not allowed.", 403);
  }

  const [access, refresh] = await Promise.all([
    getAccessToken(),
    getRefreshToken(),
  ]);

  if (access && refresh) {
    await callDjangoAuth("/auth/logout", { refresh }, access);
  }

  await clearAuthCookies();
  return NextResponse.json({
    success: true,
    message: "Logged out successfully.",
    data: {},
  });
}
