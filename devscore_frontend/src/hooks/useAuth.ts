import { useQuery } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";
import type { User } from "@/types/auth";

export const authKeys = {
  me: ["auth", "me"] as const,
};

export function useAuth(initialUser?: User) {
  const query = useQuery({
    queryKey: authKeys.me,
    queryFn: () => apiClient<User>("/users/me"),
    initialData: initialUser,
    staleTime: 60_000,
    retry: false,
  });

  return {
    user: query.data ?? initialUser ?? null,
    isLoading: query.isLoading,
    isError: query.isError,
    refetch: query.refetch,
  };
}
