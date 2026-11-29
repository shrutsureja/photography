/**
 * All HTTP to our API goes through here (docs/architecture/api-contract.md).
 * Response types come from the generated schema (`pnpm api-types`). Never log requests: paths and
 * bodies can hold share slugs, phone numbers and presigned URLs.
 */
const API_BASE = '/api/v1';

export type ApiMethod = 'GET' | 'POST' | 'PATCH' | 'DELETE';

export interface ApiRequestOptions {
  method?: ApiMethod;
  /** Sent as a JSON body. */
  json?: unknown;
  /** Sent as multipart, for the selfie. */
  form?: FormData;
  signal?: AbortSignal;
}

export const NETWORK_ERROR_CODE = 'network_error';
const UNKNOWN_ERROR_CODE = 'unknown_error';

export class ApiError extends Error {
  constructor(
    /** 0 when the request never reached the server. */
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: Record<string, unknown> = {},
    /** Seconds the server asked us to wait, from `Retry-After`. */
    readonly retryAfterSeconds: number | null = null,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function retryAfter(response: Response): number | null {
  // Our API sends whole seconds. The date form of the header is not used.
  const seconds = Number.parseInt(response.headers.get('Retry-After') ?? '', 10);
  return Number.isFinite(seconds) && seconds >= 0 ? seconds : null;
}

export function isApiError(error: unknown, status: number, code?: string): error is ApiError {
  if (!(error instanceof ApiError) || error.status !== status) return false;
  return code === undefined || error.code === code;
}

async function toApiError(response: Response): Promise<ApiError> {
  // A proxy can answer with HTML, so a body that is not our envelope is expected.
  const body: unknown = await response.json().catch(() => null);
  const error = isRecord(body) && isRecord(body.error) ? body.error : {};
  return new ApiError(
    response.status,
    typeof error.code === 'string' ? error.code : UNKNOWN_ERROR_CODE,
    typeof error.message === 'string' ? error.message : 'Something went wrong. Try again.',
    isRecord(error.details) ? error.details : {},
    retryAfter(response),
  );
}

export async function apiRequest<T>(
  path: `/${string}`,
  { method = 'GET', json, form, signal }: ApiRequestOptions = {},
): Promise<T> {
  const headers = new Headers({ Accept: 'application/json' });
  // The API refuses state changes without this header (CSRF protection).
  if (method !== 'GET') headers.set('X-Requested-With', 'photo');
  if (json !== undefined) headers.set('Content-Type', 'application/json');

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: form ?? (json === undefined ? undefined : JSON.stringify(json)),
      credentials: 'same-origin',
      signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError(0, NETWORK_ERROR_CODE, 'Check your connection and try again.');
  }

  if (!response.ok) throw await toApiError(response);
  // The API boundary: the caller names the generated type of the response. 204 has no body.
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
