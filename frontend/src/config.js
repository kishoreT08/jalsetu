const rawApiUrl = import.meta.env.VITE_API_URL?.trim().replace(/\/+$/, '');

export const API_BASE = rawApiUrl
  ? (rawApiUrl.endsWith('/api/v1') ? rawApiUrl : `${rawApiUrl}/api/v1`)
  : (import.meta.env.DEV ? 'http://127.0.0.1:8000/api/v1' : '/api/v1');
