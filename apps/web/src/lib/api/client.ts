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
  init: {
    signal?: AbortSignal;
    fetchImpl?: typeof fetch;
    params?: Record<string, string>;
    query?: Record<string, QueryValue>;
  } = {},
): Promise<ApiGetResponse<P>> {
  const doFetch = init.fetchImpl ?? fetch;
  let response: Response;
  try {
    response = await doFetch(endpoint(path, init.params, init.query), {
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

export type QueryValue = string | number | readonly (string | number)[];

export function endpoint(
  path: string,
  params: Record<string, string> = {},
  query: Record<string, QueryValue> = {},
): string {
  const resolved = path.replace(/\{([^}]+)\}/g, (_, key: string) => {
    if (!params[key]) throw new Error("Missing path parameter");
    return encodeURIComponent(params[key]);
  });
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    for (const item of Array.isArray(value) ? value : [value])
      search.append(key, String(item));
  }
  return `${API_BASE}${resolved}${search.size ? `?${search}` : ""}`;
}

/** Never retry writes: a network failure may follow a committed transaction. */
export async function apiWrite<T>(
  path: string,
  method: "POST" | "PUT" | "PATCH",
  body?: unknown,
  params?: Record<string, string>,
): Promise<T> {
  const csrf = await apiGet("/auth/csrf");
  const token = csrf.csrf_token;
  if (typeof token !== "string") throw new ApiError("invalid_response", 200);
  const headers: Record<string, string> = {
    Accept: "application/json, application/problem+json",
    "X-CSRF-Token": token,
  };
  const multipart = body instanceof FormData;
  if (body !== undefined && !multipart) headers["Content-Type"] = "application/json";
  let response: Response;
  try {
    response = await fetch(endpoint(path, params), {
      method,
      credentials: "include",
      cache: "no-store",
      headers,
      body: body === undefined ? undefined : multipart ? body : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("network", null);
  }
  if (response.status === 204) return undefined as T;
  const value = await readJson(response);
  if (!response.ok) {
    if (isProblem(value)) throw new ApiError("problem", response.status, value);
    throw new ApiError(
      response.status >= 500 ? "unavailable" : "invalid_response",
      response.status,
    );
  }
  if (value === undefined) throw new ApiError("invalid_response", response.status);
  return value as T;
}

export type ExportFormat = "json" | "csv" | "md";
/** Existing API exports are authenticated, bounded attachments, never source rows. */
export async function apiExport(
  identifier: string,
  format: ExportFormat,
  init: { signal?: AbortSignal; fetchImpl?: typeof fetch } = {},
) {
  if (!/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(identifier))
    throw new ApiError("invalid_response", null);
  const media = { json: "application/json", csv: "text/csv", md: "text/markdown" }[
    format
  ];
  let response: Response;
  try {
    response = await (init.fetchImpl ?? fetch)(
      endpoint("/runs/{identifier}/export", { identifier }, { format }),
      {
        method: "GET",
        credentials: "include",
        cache: "no-store",
        headers: { Accept: media + ", application/problem+json" },
        signal: init.signal,
      },
    );
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("network", null);
  }
  if (!response.ok) {
    const body = await readJson(response);
    if (isProblem(body)) throw new ApiError("problem", response.status, body);
    throw new ApiError(
      response.status >= 500 ? "unavailable" : "invalid_response",
      response.status,
    );
  }
  if (response.headers.get("Content-Type")?.split(";")[0] !== media)
    throw new ApiError("invalid_response", response.status);
  const blob = await response.blob();
  if (blob.size > 1048576) throw new ApiError("invalid_response", response.status);
  return { blob, filename: `analysis-${identifier}.${format}` };
}
