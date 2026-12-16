import { cookies } from "next/headers";

import {
  ACCESS_TOKEN_COOKIE,
  ACCESS_TOKEN_MAX_AGE,
  authCookieOptions,
  REFRESH_TOKEN_COOKIE,
  REFRESH_TOKEN_MAX_AGE,
} from "@/lib/auth-cookies";

export { ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE };

interface AuthTokens {
  access: string;
  refresh?: string;
}

export async function getAccessToken(): Promise<string | undefined> {
  const store = await cookies();
  return store.get(ACCESS_TOKEN_COOKIE)?.value;
}

export async function getRefreshToken(): Promise<string | undefined> {
  const store = await cookies();
  return store.get(REFRESH_TOKEN_COOKIE)?.value;
}

/**
 * Persist JWT cookies. Only call this from a route handler or server action;
 * Server Components cannot set cookies.
 */
export async function setAuthCookies({ access, refresh }: AuthTokens): Promise<void> {
  const store = await cookies();
  store.set(ACCESS_TOKEN_COOKIE, access, authCookieOptions(ACCESS_TOKEN_MAX_AGE));
  if (refresh) {
    store.set(
      REFRESH_TOKEN_COOKIE,
      refresh,
      authCookieOptions(REFRESH_TOKEN_MAX_AGE)
    );
  }
}

export async function clearAuthCookies(): Promise<void> {
  const store = await cookies();
  store.delete(ACCESS_TOKEN_COOKIE);
  store.delete(REFRESH_TOKEN_COOKIE);
}
