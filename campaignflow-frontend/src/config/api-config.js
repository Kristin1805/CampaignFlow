export const API_BASE_PATH = '/api/';
export const API_TIMEOUT_MS = 30_000;

export const AUTH_ENDPOINTS = Object.freeze({
    csrf: 'auth/csrf/',
    register: 'auth/register/',
    login: 'auth/login/',
    logout: 'auth/logout/',
    me: 'auth/me/'
});