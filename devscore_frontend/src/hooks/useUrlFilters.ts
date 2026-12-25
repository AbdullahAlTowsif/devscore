"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef } from "react";

type ParamUpdateValue = string | number | null | undefined;

export function useUrlFilters() {
  const searchParams = useSearchParams();
  const pathname = usePathname();
  const router = useRouter();
  const searchRef = useRef(searchParams.toString());
  const pathnameRef = useRef(pathname);

  useEffect(() => {
    searchRef.current = searchParams.toString();
    pathnameRef.current = pathname;
  }, [searchParams, pathname]);

  const replaceQuery = useCallback(
    (next: URLSearchParams) => {
      const query = next.toString();
      searchRef.current = query;
      router.replace(query ? `${pathnameRef.current}?${query}` : pathnameRef.current, {
        scroll: false,
      });
    },
    [router]
  );

  const setParams = useCallback(
    (
      updates: Record<string, ParamUpdateValue>,
      options?: { resetPage?: boolean }
    ) => {
      const next = new URLSearchParams(searchRef.current);
      for (const [key, value] of Object.entries(updates)) {
        if (value === null || value === undefined || value === "") {
          next.delete(key);
        } else {
          next.set(key, String(value));
        }
      }
      if (options?.resetPage && !("page" in updates)) {
        next.delete("page");
      }
      replaceQuery(next);
    },
    [replaceQuery]
  );

  const clearParams = useCallback(
    (keys: readonly string[]) => {
      const next = new URLSearchParams(searchRef.current);
      for (const key of keys) {
        next.delete(key);
      }
      next.delete("page");
      replaceQuery(next);
    },
    [replaceQuery]
  );

  return { searchParams, setParams, clearParams };
}
