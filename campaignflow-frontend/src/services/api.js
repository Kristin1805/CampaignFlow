import { API_BASE_PATH, API_TIMEOUT_MS, AUTH_ENDPOINTS } from '../config/api-config.js';
import { getApiSessionGeneration, reportApiUnauthorized } from './api-session-events.js';

const METHODS = new Set(['GET', 'HEAD', 'OPTIONS', 'POST', 'PUT', 'PATCH', 'DELETE']);
const SAFE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS']);
const AUTH_REQUESTS = new Set(Object.values(AUTH_ENDPOINTS));
const DUMMY_ORIGIN = 'https://campaignflow.invalid';

export class ApiError extends Error {
  constructor(message, { kind = 'http', status = 0, data = null, requestId = null, retryAfter = null } = {}) {
    super(message);
    this.name = 'ApiError';
    this.kind = kind;
    this.status = status;
    this.data = data;
    this.requestId = requestId;
    this.retryAfter = retryAfter;
  }
}

function relativeApiPath(endpoint) {
  // Paths are application-controlled endpoint names, not arbitrary URLs.
  // Django URL definitions have trailing slashes.
  if (typeof endpoint !== 'string' || !/^[A-Za-z0-9._~-]+(?:\/[A-Za-z0-9._~-]+)*\/$/.test(endpoint) ||
      endpoint.split('/').some(part => part === '.' || part === '..')) {
    throw new TypeError('Expected a relative API endpoint with a trailing slash.');
  }

  return API_BASE_PATH + endpoint;
}

export function buildApiUrl(endpoint, query = {}) {
  const url = new URL(relativeApiPath(endpoint), DUMMY_ORIGIN);
  const entries = query instanceof URLSearchParams ? [...query.entries()] : Object.entries(query);
  for (const [key, value] of entries) {
    if (value === undefined || value === null) continue;
    if (typeof value !== 'string' && typeof value !== 'boolean' &&
        !(typeof value === 'number' && Number.isFinite(value))) {
      throw new TypeError('Query values must be strings, finite numbers or booleans.');
    }
    if (url.searchParams.has(key)) throw new TypeError('Duplicate query parameter: ' + key);
    url.searchParams.set(key, String(value));
  }

  return url.pathname + url.search;
}

function statusMessage(status) {
  if (status === 400) return 'The request could not be validated.';
  if (status === 401) return 'Authentication is required or credentials are invalid.';
  if (status === 403) return 'Access denied or CSRF verification failed.';
  if (status === 404) return 'The requested resource was not found.';
  if (status === 409) return 'The resource has changed. Refresh and try again.';
  if (status === 429) return 'Too many requests. Please try again later.';
  if (status >= 500) return 'The server is temporarily unable to complete the request.';
  return 'The request failed.';
}

function responseMeta(response) {
  return {
    status: response.status,
    requestId: response.headers.get('X-Request-ID'),
    retryAfter: response.headers.get('Retry-After'),
  };
}

function isJson(response) {
  const contentType = (response.headers.get('Content-Type') || '').split(';')[0].trim().toLowerCase();
  return contentType === 'application/json' || contentType.endsWith('+json');
}

async function parseResponse(response, method, responseType) {
  const meta = responseMeta(response);

  if (!response.ok) {
    // Do not surface arbitrary HTML error pages or internal server details.
    const data = isJson(response) && response.status < 500 ? await response.json().catch(error => {
      if (error?.name === 'AbortError') throw error;
      return null;
    }) : null;
    throw new ApiError(statusMessage(response.status), { ...meta, data });
  }

  if (response.status === 204 || response.status === 205 || method === 'HEAD') return null;

  if (responseType === 'blob') {
    if ((response.headers.get('Content-Type') || '').toLowerCase().includes('text/html')) {
      throw new ApiError('Unexpected HTML response. Check the API proxy.', { ...meta, kind: 'protocol' });
    }
    return response.blob();
  }

  if (!isJson(response)) {
    throw new ApiError('Expected a JSON response. Check the API proxy and URL.', { ...meta, kind: 'protocol' });
  }

  try {
    return await response.json();
  } catch (error) {
    if (error?.name === 'AbortError') throw error;
    throw new ApiError('The API returned invalid JSON.', { ...meta, kind: 'protocol' });
  }
}

export function createApiClient({ fetchImpl = globalThis.fetch, timeoutMs = API_TIMEOUT_MS, onUnauthorized, getSessionGeneration = () => 0 } = {}) {
  if (typeof fetchImpl !== 'function') throw new TypeError('Fetch is required.');
  if (!Number.isFinite(timeoutMs) || timeoutMs <= 0) throw new TypeError('Invalid timeout.');

  async function send(url, method, { body, csrfToken, signal, responseType = 'json' } = {}) {
    const headers = new Headers({ Accept: responseType === 'blob' ? '*/*' : 'application/json' });
    let payload;
    if (body !== undefined) {
      if (body instanceof FormData) {
        payload = body; // Browser sets the multipart boundary.
      } else {
        headers.set('Content-Type', 'application/json');
        payload = JSON.stringify(body);
      }
    }

    if (csrfToken) headers.set('X-CSRFToken', csrfToken);

    const response = await fetchImpl(url, {
      method,
      headers,
      body: payload,
      signal,
      credentials: 'same-origin',
      mode: 'same-origin',
      cache: 'no-store',
      redirect: 'error',
    });

    return parseResponse(response, method, responseType);
  }

  async function request(endpoint, { method = 'GET', query = {}, body, signal, responseType = 'json', authRequired = !AUTH_REQUESTS.has(endpoint) } = {}) {
    method = method.toUpperCase();
    if (!METHODS.has(method)) throw new TypeError('Unsupported HTTP method.');
    if (SAFE_METHODS.has(method) && body !== undefined) throw new TypeError('Safe requests cannot contain a body.');
    if (!['json', 'blob'].includes(responseType)) throw new TypeError('Unsupported response type.');
    const url = buildApiUrl(endpoint, query);
    const generation = getSessionGeneration();
    const controller = new AbortController();
    let timedOut = false;
    let attemptedEndpoint = false;
    const abort = () => controller.abort();
    if (signal?.aborted) abort();
    else signal?.addEventListener('abort', abort, { once: true });
    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);

    try {
      if (controller.signal.aborted) throw new ApiError('The request was cancelled.', { kind: 'aborted' });
      let csrfToken;
      if (!SAFE_METHODS.has(method)) {
        // Obtain the current masked token before each mutation. Django rotates
        // the underlying CSRF secret on login; no stale browser-storage token.
        const csrf = await send(buildApiUrl(AUTH_ENDPOINTS.csrf), 'GET', { signal: controller.signal });
        if (typeof csrf?.csrf_token !== 'string' || !csrf.csrf_token) {
          throw new ApiError('The server did not return a CSRF token.', { kind: 'protocol' });
        }
        csrfToken = csrf.csrf_token;
      }

      if (controller.signal.aborted) throw new ApiError('The request was cancelled.', { kind: 'aborted' });
      attemptedEndpoint = true;
      return await send(url, method, { body, signal: controller.signal, csrfToken, responseType });
    } catch (error) {
      if (timedOut) throw new ApiError('The request timed out. Check its result before retrying.', { kind: 'timeout' });
      if (controller.signal.aborted) throw new ApiError('The request was cancelled.', { kind: 'aborted' });
      if (error instanceof ApiError) {
        // Never treat auth/login failures, CSRF/403, or stale requests as session expiration.
        if (attemptedEndpoint && error.status === 401 && authRequired && !AUTH_REQUESTS.has(endpoint) && generation === getSessionGeneration()) {
          try { onUnauthorized?.({ endpoint, method, generation }); } catch { /* preserve original error */ }
        }
        throw error;
      }
      throw new ApiError('Unable to reach the API. Check the connection and Django server.', { kind: 'network' });
    } finally {
      clearTimeout(timer);
      signal?.removeEventListener('abort', abort);
    }
  }

  const get = (endpoint, options = {}) => request(endpoint, { ...options, method: 'GET' });
  const post = (endpoint, body, options = {}) => request(endpoint, { ...options, body, method: 'POST' });
  const put = (endpoint, body, options = {}) => request(endpoint, { ...options, body, method: 'PUT' });
  const patch = (endpoint, body, options = {}) => request(endpoint, { ...options, body, method: 'PATCH' });
  const remove = (endpoint, options = {}) => request(endpoint, { ...options, method: 'DELETE' });

  return Object.freeze({ request, get, post, put, patch, delete: remove });
}

export const api = createApiClient({ onUnauthorized: reportApiUnauthorized, getSessionGeneration: getApiSessionGeneration });
export default api;
