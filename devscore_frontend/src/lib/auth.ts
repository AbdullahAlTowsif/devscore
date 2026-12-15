import { cookies } from "next/headers";

export const ACCESS_TOKEN_COOKIE = "devscore_access_token";
export const REFRESH_TOKEN_COOKIE = "devscore_refresh_token";

const ACCESS_TOKEN_MAX_AGE = 15 * 60;
const REFRESH_TOKEN_MAX_AGE = 7 * 24 * 60 * 60;

interface AuthTokens {
  access: string;
  refresh?: string;
}

function cookieOptions(maxAge: number) {
  return {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax" as const,
    path: "/",
    maxAge,
  };
}

export async function getAccessToken(): Promise<string | undefined> {
  const store = await cookies();
  return store.get(ACCESS_TOKEN_COOKIE)?.value;
}

/**
 * Persist JWT cookies. Only call this from a route handler or server action;
 * Server Components cannot set cookies.
 */
export async function setAuthCookies({ access, refresh }: AuthTokens): Promise<void> {
  const store = await cookies();
  store.set(ACCESS_TOKEN_COOKIE, access, cookieOptions(ACCESS_TOKEN_MAX_AGE));
  if (refresh) {
    store.set(REFRESH_TOKEN_COOKIE, refresh, cookieOptions(REFRESH_TOKEN_MAX_AGE));
  }
}

export async function clearAuthCookies(): Promise<void> {
  const store = await cookies();
  store.delete(ACCESS_TOKEN_COOKIE);
  store.delete(REFRESH_TOKEN_COOKIE);
}
