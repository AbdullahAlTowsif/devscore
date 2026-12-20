import { NextResponse, type NextRequest } from "next/server";

import {
  ACCESS_TOKEN_COOKIE,
  ACCESS_TOKEN_MAX_AGE,
  authCookieOptions,
  REFRESH_TOKEN_COOKIE,
  REFRESH_TOKEN_MAX_AGE,
} from "@/lib/auth-cookies";
import { verifyAccessToken } from "@/lib/jwt";
import { refreshTokensSingleFlight, type TokenPair } from "@/lib/refresh";
import { ROLE_HOME, type UserRole } from "@/types/auth";

const ROLE_RULES: Array<{ prefix: string; role: UserRole }> = [
  { prefix: "/dashboard", role: "candidate" },
  { prefix: "/recruiter", role: "recruiter" },
  { prefix: "/admin", role: "admin" },
  { prefix: "/attempt", role: "candidate" },
];

const ANY_AUTH_PREFIXES = ["/account"];
const TOKEN_PAGES = ["/verify-email", "/reset-password"];

function requiredRoleFor(pathname: string): UserRole | null {
  for (const rule of ROLE_RULES) {
    if (pathname === rule.prefix || pathname.startsWith(`${rule.prefix}/`)) {
      return rule.role;
    }
  }
  return null;
}

function requiresAnyAuthenticatedRole(pathname: string): boolean {
  return ANY_AUTH_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
  );
}

function requestHeadersWithTokens(
  request: NextRequest,
  tokens: TokenPair
): Headers {
  const headers = new Headers(request.headers);
  const cookiePairs = new Map<string, string>();
  for (const cookie of request.cookies.getAll()) {
    cookiePairs.set(cookie.name, cookie.value);
  }
  cookiePairs.set(ACCESS_TOKEN_COOKIE, tokens.access);
  cookiePairs.set(REFRESH_TOKEN_COOKIE, tokens.refresh);
  headers.set(
    "cookie",
    Array.from(cookiePairs.entries())
      .map(([name, value]) => `${name}=${value}`)
      .join("; ")
  );
  return headers;
}

function setResponseTokens(response: NextResponse, tokens: TokenPair): void {
  response.cookies.set(
    ACCESS_TOKEN_COOKIE,
    tokens.access,
    authCookieOptions(ACCESS_TOKEN_MAX_AGE)
  );
  response.cookies.set(
    REFRESH_TOKEN_COOKIE,
    tokens.refresh,
    authCookieOptions(REFRESH_TOKEN_MAX_AGE)
  );
}

function clearResponseTokens(response: NextResponse): void {
  response.cookies.delete(ACCESS_TOKEN_COOKIE);
  response.cookies.delete(REFRESH_TOKEN_COOKIE);
}

function redirectTo(request: NextRequest, pathname: string): NextResponse {
  const url = request.nextUrl.clone();
  url.pathname = pathname;
  url.search = "";
  return NextResponse.redirect(url);
}

export async function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const requiredRole = requiredRoleFor(pathname);
  const isProtected =
    requiredRole !== null || requiresAnyAuthenticatedRole(pathname);
  const isAuthPage = pathname === "/login" || pathname === "/register";
  const isTokenPage = TOKEN_PAGES.includes(pathname);

  if (!isProtected && !isAuthPage) {
    const response = NextResponse.next();
    if (isTokenPage) {
      response.headers.set("Referrer-Policy", "no-referrer");
      response.headers.set("Cache-Control", "no-store");
    }
    return response;
  }

  let payload = null;
  const access = request.cookies.get(ACCESS_TOKEN_COOKIE)?.value;
  if (access) {
    payload = await verifyAccessToken(access);
  }

  let refreshedTokens: TokenPair | null = null;
  if (!payload) {
    const refresh = request.cookies.get(REFRESH_TOKEN_COOKIE)?.value;
    if (refresh) {
      const tokens = await refreshTokensSingleFlight(refresh);
      if (tokens) {
        payload = await verifyAccessToken(tokens.access);
        if (payload) {
          refreshedTokens = tokens;
        }
      }
    }
  }

  const makeNextResponse = () => {
    if (refreshedTokens) {
      return NextResponse.next({
        request: { headers: requestHeadersWithTokens(request, refreshedTokens) },
      });
    }
    return NextResponse.next();
  };

  const hadStaleCookies = Boolean(
    request.cookies.get(ACCESS_TOKEN_COOKIE) ||
      request.cookies.get(REFRESH_TOKEN_COOKIE)
  );

  if (isAuthPage) {
    if (payload) {
      const response = redirectTo(request, ROLE_HOME[payload.role]);
      if (refreshedTokens) {
        setResponseTokens(response, refreshedTokens);
      }
      return response;
    }
    const response = NextResponse.next();
    if (hadStaleCookies) {
      clearResponseTokens(response);
    }
    return response;
  }

  if (!payload) {
    const loginUrl = request.nextUrl.clone();
    loginUrl.pathname = "/login";
    loginUrl.search = "";
    loginUrl.searchParams.set(
      "next",
      `${pathname}${request.nextUrl.search}`
    );
    const response = NextResponse.redirect(loginUrl);
    if (hadStaleCookies) {
      clearResponseTokens(response);
    }
    return response;
  }

  if (requiredRole && payload.role !== requiredRole) {
    const response = redirectTo(request, ROLE_HOME[payload.role]);
    if (refreshedTokens) {
      setResponseTokens(response, refreshedTokens);
    }
    return response;
  }

  const response = makeNextResponse();
  if (refreshedTokens) {
    setResponseTokens(response, refreshedTokens);
  }
  return response;
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/recruiter/:path*",
    "/admin/:path*",
    "/attempt/:path*",
    "/account/:path*",
    "/login",
    "/register",
    "/verify-email",
    "/reset-password",
  ],
};
