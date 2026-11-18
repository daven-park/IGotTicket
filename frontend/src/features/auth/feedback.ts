interface AuthHttpFailure {
  response?: {
    status?: number;
    data?: { message?: unknown };
    headers?: Record<string, unknown>;
  };
}

export function authErrorMessage(error: unknown, fallback: string): string {
  const message = (error as AuthHttpFailure | null | undefined)?.response?.data?.message;
  return typeof message === 'string' && message ? message : fallback;
}

export function loginRetryAfterSeconds(error: unknown): number | null {
  const response = (error as AuthHttpFailure | null | undefined)?.response;
  if (response?.status !== 429) return null;
  return Math.max(1, Number(response.headers?.['retry-after']) || 1);
}
