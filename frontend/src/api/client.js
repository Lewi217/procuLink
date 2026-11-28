// Base URL of the ProcuLink API (see docs/backend.md). Override with VITE_API_URL.
export const BASE_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8030/api').replace(/\/$/, '');

const ACCESS_KEY = 'pl_access_token';
const REFRESH_KEY = 'pl_refresh_token';

export const tokens = {
  get access() { return localStorage.getItem(ACCESS_KEY); },
  get refresh() { return localStorage.getItem(REFRESH_KEY); },
  set({ accessToken, refreshToken }) {
    if (accessToken) localStorage.setItem(ACCESS_KEY, accessToken);
    if (refreshToken) localStorage.setItem(REFRESH_KEY, refreshToken);
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
    localStorage.removeItem('token'); // legacy key from the mock build
  },
};

/** Error carrying the API's error envelope: { code, message, fields } plus HTTP status. */
export class ApiError extends Error {
  constructor(status, error = {}) {
    super(error.message || 'Something went wrong. Please try again.');
    this.status = status;
    this.code = error.code || 'ERROR';
    this.fields = error.fields || {};
  }
}

let onSessionExpired = () => {};
export const setSessionExpiredHandler = (fn) => { onSessionExpired = fn; };

let refreshing = null;
async function refreshAccessToken() {
  if (!tokens.refresh) return false;
  refreshing ??= fetch(`${BASE_URL}/auth/refresh`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refreshToken: tokens.refresh }),
  })
    .then(async (r) => {
      if (!r.ok) return false;
      const body = await r.json();
      tokens.set({ accessToken: body.data.accessToken });
      return true;
    })
    .catch(() => false)
    .finally(() => { refreshing = null; });
  return refreshing;
}

function buildQuery(params) {
  if (!params) return '';
  const q = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') q.append(k, v);
  });
  const s = q.toString();
  return s ? `?${s}` : '';
}

/**
 * Call the API. Resolves to the full envelope `{ success, data, meta }` (or null for 204).
 * Throws ApiError on failure. Transparently refreshes an expired access token once.
 */
export async function apiClient(endpoint, { method = 'GET', body, params, auth = true, _retried = false } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (auth && tokens.access) headers.Authorization = `Bearer ${tokens.access}`;

  let response;
  try {
    response = await fetch(`${BASE_URL}${endpoint}${buildQuery(params)}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, { code: 'NETWORK_ERROR', message: 'Cannot reach the ProcuLink server. Check your connection.' });
  }

  if (response.status === 401 && auth && tokens.refresh && !_retried && !endpoint.startsWith('/auth/')) {
    if (await refreshAccessToken()) {
      return apiClient(endpoint, { method, body, params, auth, _retried: true });
    }
    tokens.clear();
    onSessionExpired();
  }

  if (response.status === 204) return null;
  const payload = await response.json().catch(() => null);
  if (!response.ok || payload?.success === false) {
    throw new ApiError(response.status, payload?.error || { message: `Request failed (${response.status})` });
  }
  return payload;
}

export const api = {
  get: (url, params) => apiClient(url, { params }),
  post: (url, body) => apiClient(url, { method: 'POST', body }),
  put: (url, body) => apiClient(url, { method: 'PUT', body }),
  del: (url) => apiClient(url, { method: 'DELETE' }),
};
