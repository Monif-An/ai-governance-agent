// Where the oversight API runs (agent/governance_api). `localhost`, not 127.0.0.1,
// so the page's origin matches the CORS origin the API allows (http://localhost:4200).
export const environment = {
  apiBaseUrl: 'http://localhost:8000',
};
