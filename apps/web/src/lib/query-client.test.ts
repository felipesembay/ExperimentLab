import { describe, expect, it } from "vitest";

import { ApiError } from "./api/client";
import { shouldRetry } from "./query-client";

describe("shouldRetry", () => {
  it("retries network failures and 5xx up to the limit", () => {
    expect(shouldRetry(0, new ApiError("network", null))).toBe(true);
    expect(shouldRetry(1, new ApiError("unavailable", 502))).toBe(true);
    expect(shouldRetry(2, new ApiError("network", null))).toBe(false);
  });

  it.each([400, 401, 403, 404, 409, 413, 422, 429])("never retries %i", (status) => {
    expect(shouldRetry(0, new ApiError("problem", status))).toBe(false);
  });
});
