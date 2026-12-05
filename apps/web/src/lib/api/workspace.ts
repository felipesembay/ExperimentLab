import { useQuery } from "@tanstack/react-query";
import { apiGet, ApiError } from "./client";

export interface Session {
  authenticated: boolean;
  read_only: boolean;
  expires_at?: string;
  user: { id: string; email: string; locale: string } | null;
}
export function useSession() {
  return useQuery({
    queryKey: ["session"],
    queryFn: async ({ signal }) => {
      const data = await apiGet("/auth/session", { signal });
      if (typeof data.authenticated !== "boolean" || typeof data.read_only !== "boolean")
        throw new ApiError("invalid_response", 200);
      if (
        data.authenticated &&
        (!data.user ||
          typeof data.user !== "object" ||
          typeof (data.user as Record<string, unknown>).id !== "string")
      )
        throw new ApiError("invalid_response", 200);
      return data as unknown as Session;
    },
    staleTime: 0,
    refetchOnWindowFocus: true,
  });
}

/** Public metadata only; retained across account changes. Unknown state fails closed. */
export function useDeployment() {
  return useQuery({
    queryKey: ["api", "deployment"],
    queryFn: ({ signal }) => apiGet("/deployment", { signal }),
    staleTime: 30000,
  });
}
