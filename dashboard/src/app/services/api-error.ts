import { HttpErrorResponse } from '@angular/common/http';

function unreachable(baseUrl: string): string {
  return `Cannot reach the agent at ${baseUrl}. Is the API running (python -m governance_api)?`;
}

/** The API's `detail`: a string from the service, a list from request validation. */
function detailText(err: HttpErrorResponse): string {
  const detail: unknown = err.error?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => (typeof d?.msg === 'string' ? d.msg : JSON.stringify(d))).join('; ');
  }
  return '';
}

/** An API failure in words, with its status (for reads: the lists, the figures). */
export function apiErrorText(err: HttpErrorResponse, baseUrl: string): string {
  if (err.status === 0) return unreachable(baseUrl);
  const text = detailText(err);
  return `The agent's API answered ${err.status}${text ? `: ${text}` : ''}`;
}

const REFUSAL: Record<number, string> = {
  403: 'Not permitted',
  404: 'Not found',
  409: 'Not possible',
  422: 'Missing or invalid',
};

/** A refused review in the reviewer's words: what kind of refusal, then the API's reason. */
export function reviewRefusalText(err: HttpErrorResponse, baseUrl: string): string {
  if (err.status === 0) return unreachable(baseUrl);
  const kind = REFUSAL[err.status];
  if (!kind) return apiErrorText(err, baseUrl);
  const text = detailText(err);
  if (!text) return `${kind}.`;
  return /[.!?]$/.test(text) ? `${kind}: ${text}` : `${kind}: ${text}.`;
}
