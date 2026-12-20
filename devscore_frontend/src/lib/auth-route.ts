import { ROLE_HOME, type UserRole } from "@/types/auth";

/** Only honour a relative ?next path when it belongs to the user's role area. */
export function resolvePostAuthPath(role: UserRole, nextPath?: string): string {
  const home = ROLE_HOME[role];
  if (
    nextPath &&
    nextPath.startsWith("/") &&
    !nextPath.startsWith("//") &&
    (nextPath === home || nextPath.startsWith(`${home}/`))
  ) {
    return nextPath;
  }
  return home;
}
