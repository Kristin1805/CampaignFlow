import api from './api.js';
import { AUTH_ENDPOINTS } from '../config/api-config.js';

export const authApi = Object.freeze({
    csrf: options => api.get(AUTH_ENDPOINTS.csrf, options),

    me: options => api.get(AUTH_ENDPOINTS.me, options),

    login: ({ email, password }, options) =>
        api.post(AUTH_ENDPOINTS.login, { email, password }, options),

    register: ({ email, nickname, first_name, last_name, password }, options) =>
        api.post(AUTH_ENDPOINTS.register, {
            email,
            nickname,
            first_name,
            last_name,
            password
        }, options),

    logout: options =>
        api.post(AUTH_ENDPOINTS.logout, undefined, options)
});