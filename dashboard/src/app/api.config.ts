import { InjectionToken } from '@angular/core';
import { environment } from '../environments/environment';

/** Base URL of the oversight API; overridable in tests and deployments. */
export const API_BASE_URL = new InjectionToken<string>('API_BASE_URL', {
  providedIn: 'root',
  factory: () => environment.apiBaseUrl,
});
