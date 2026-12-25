import { internalUrl, isApplicationPath } from '../core/route-matcher.js';

export function safeReturnPath(value, resolve) {
    if (typeof value !== 'string' || value.length > 2048 || typeof resolve !== 'function') return '/';
    try {
        const url = internalUrl(value);
        if (!isApplicationPath(url.pathname)) return '/';
        const destination = url.pathname + url.search + url.hash;
        const match = resolve(destination);
        // Only known protected routes may be post-login destinations.
        if (!match?.route?.meta?.requiresAuth || ['login', 'register', 'logout'].includes(match.route.name)) return '/';
        return destination;
    } catch { return '/'; }
}

export function loginPath(next, resolve, { registered = false } = {}) {
    const query = new URLSearchParams();
    const checked = safeReturnPath(next, resolve);
    if (checked !== '/') query.set('next', checked);
    if (registered) query.set('registered', '1');
    return '/login' + (query.size ? '?' + query.toString() : '');
}

export function registerPath(next, resolve) {
    const checked = safeReturnPath(next, resolve);
    return checked === '/' ? '/register' : '/register?' + new URLSearchParams({ next: checked }).toString();
}

export async function authenticationGuard(context) {
    const status = (await context.auth.ensureSession()).status;
    if (status === 'authenticated') return true;
    if (status === 'unauthenticated') return { redirect: loginPath(context.url, context.resolve) };
    return { status: 503 };
}
