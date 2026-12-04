import { queryOptions } from "@tanstack/react-query";

import { apiGet } from "./client";

/** Query keys are namespaced by API path so invalidation stays predictable. */
export const systemQueries = {
  health: () =>
    queryOptions({
      queryKey: ["api", "/health"] as const,
      queryFn: ({ signal }) => apiGet("/health", { signal }),
      refetchInterval: 30_000,
    }),
  version: () =>
    queryOptions({
      queryKey: ["api", "/version"] as const,
      queryFn: ({ signal }) => apiGet("/version", { signal }),
      staleTime: 5 * 60_000,
    }),
};
