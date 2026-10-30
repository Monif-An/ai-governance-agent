import { HttpErrorResponse } from '@angular/common/http';

/** An API failure in words. `detail` is a string from the service, a list from request validation. */
export function apiErrorText(err: HttpErrorResponse, baseUrl: string): string {
  if (err.status === 0) {
    return `Cannot reach the agent at ${baseUrl}. Is the API running (python -m governance_api)?`;
  }
  const detail: unknown = err.error?.detail;
  let text = '';
  if (typeof detail === 'string') {
    text = detail;
  } else if (Array.isArray(detail)) {
    text = detail
      .map((d) => (typeof d?.msg === 'string' ? d.msg : JSON.stringify(d)))
      .join('; ');
  }
  return `The agent's API answered ${err.status}${text ? `: ${text}` : ''}`;
}
