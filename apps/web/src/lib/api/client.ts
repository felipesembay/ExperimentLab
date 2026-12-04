import type { components, paths } from "./schema";

/** Base path of the versioned API, served same-origin through a Next rewrite. */
export const API_BASE = "/api/v1";

export type Schemas = components["schemas"];

type GetPath = {
  [P in keyof paths]: paths[P] extends { get: object } ? P : never;
}[keyof paths];

type JsonOk<Op> = Op extends {
  responses: { 200: { content: { "application/json": infer Body } } };
}
  ? Body
  : never;

/** Parameter-free GET paths below `/api/v1`, typed from the generated OpenAPI. */
export type ApiGetPath = GetPath extends `${typeof API_BASE}${infer Rest}` ? Rest : never;

export type ApiGetResponse<P extends ApiGetPath> = JsonOk<
  paths[`${typeof API_BASE}${P}`]["get"]
>;

/** RFC 9457 problem document emitted by the API (see apps/api errors.py). */
export interface Problem {
  type: string;
  title: string;
  status: number;
  detail: string;
  instance: string;
  request_id: string;
}

/**
 * - problem: the API answered with an RFC 9457 document.
 * - network: no HTTP response at all (offline, DNS, refused before the web server).
 * - unavailable: a 5xx without a problem body, e.g. the web server's rewrite could
 *   not reach the API process (stopped, crashed, gateway timeout).
 * - invalid_response: any other unexpected body (non-JSON success, non-problem 4xx).
 */
export type ApiErrorKind = "problem" | "network" | "unavailable" | "invalid_response";

/**
 * A failed API call. `problem` carries the server's RFC 9457 body when present;
 * nothing from the request is echoed (the API never returns submitted values).
 */
export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | null;
  readonly problem: Problem | null;

  constructor(kind: ApiErrorKind, status: number | null, problem: Problem | null = null) {
    super(problem ? `${problem.status} ${problem.detail}` : kind);
    this.name = "ApiError";
    this.kind = kind;
    this.status = status;
    this.problem = problem;
  }
}

function isProblem(value: unknown): value is Problem {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  return (
    typeof v.title === "string" &&
    typeof v.status === "number" &&
    typeof v.detail === "string" &&
    typeof v.request_id === "string"
  );
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return undefined;
  }
}

/**
 * Typed GET for the API. Sends cookies (session) and never caches private data.
 * Throws {@link ApiError}; callers render localized messages from its fields.
 */
export async function apiGet<P extends ApiGetPath>(
  path: P,
  init: { signal?: AbortSignal; fetchImpl?: typeof fetch } = {},
): Promise<ApiGetResponse<P>> {
  const doFetch = init.fetchImpl ?? fetch;
  let response: Response;
  try {
    response = await doFetch(`${API_BASE}${path}`, {
      method: "GET",
      credentials: "include",
      cache: "no-store",
      headers: { Accept: "application/json, application/problem+json" },
      signal: init.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("network", null);
  }
  const body = await readJson(response);
  if (!response.ok) {
    if (isProblem(body)) throw new ApiError("problem", response.status, body);
    throw new ApiError(
      response.status >= 500 ? "unavailable" : "invalid_response",
      response.status,
    );
  }
  if (body === undefined) throw new ApiError("invalid_response", response.status);
  return body as ApiGetResponse<P>;
}
