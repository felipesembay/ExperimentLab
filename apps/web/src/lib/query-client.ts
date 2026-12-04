import { QueryClient } from "@tanstack/react-query";

import { ApiError } from "./api/client";

const MAX_RETRIES = 2;

/**
 * Retry only transient failures (network, 5xx). Never retry 4xx: client errors
 * will not heal and retrying a 429 would only deepen the rate limit.
 */
export function shouldRetry(failureCount: number, error: unknown): boolean {
  if (failureCount >= MAX_RETRIES) return false;
  if (error instanceof ApiError && error.status !== null) {
    return error.status >= 500;
  }
  return true;
}

export function makeQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        retry: shouldRetry,
        refetchOnWindowFocus: false,
      },
      mutations: { retry: false },
    },
  });
}
