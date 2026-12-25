const DEFAULT_ORIGIN = 'https://campaignflow.invalid';
const PARAM = /^[A-Za-z_][A-Za-z0-9_]*$/;
const STATIC = /^[A-Za-z0-9._~-]+$/;
const UNSAFE_SEGMENT = /[\/\\\u0000-\u0020\u007f]/;

export function internalUrl(value, origin = DEFAULT_ORIGIN) {
    if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//') || /[\\\u0000-\u0020\u007f]/.test(value)) throw new TypeError('Expected an internal application URL');
    const base = new URL(origin);
    const url = new URL(value, base);
    if (url.origin !== base.origin || url.pathname.startsWith('//')) throw new TypeError('External URL is not allowed');
    return url;
}

export function isApplicationPath(pathname) {
    let path;
    try { path = decodeURIComponent(pathname); } catch { return false; }
    return path.startsWith('/') && !path.startsWith('//') && !/^\/(?:api|dev|assets|static|media|public|src|@vite|@fs|@id|node_modules)(?:\/|$)/i.test(path) &&
        !/\.[A-Za-z0-9]{1,10}\/?$/.test(path);
}

function decodeSegment(segment) {
    const value = decodeURIComponent(segment);
    if (!value || value === '.' || value === '..' || UNSAFE_SEGMENT.test(value)) throw new Error('Invalid segment');
    return value;
}

function parsePattern(path) {
    if (typeof path !== 'string' || !path.startsWith('/') || (path !== '/' && path.endsWith('/'))) throw new TypeError('Route patterns must be absolute, with no trailing slash except /');
    const seen = new Set();
    return path === '/' ? [] : path.slice(1).split('/').map(segment => {
        if (segment.startsWith(':')) {
            const name = segment.slice(1);
            if (!PARAM.test(name) || seen.has(name)) throw new TypeError('Invalid or duplicate route parameter');
            seen.add(name);
            return { kind: 'param', value: name };
        }
        if (!STATIC.test(segment) || segment === '.' || segment === '..') throw new TypeError('Invalid static route segment');
        return { kind: 'static', value: segment };
    });
}

function pathSegments(pathname) {
    if (!pathname.startsWith('/')) return null;
    const trimmed = pathname === '/' ? '' : pathname.slice(1).replace(/\/$/, '');
    if (!trimmed) return pathname === '/' ? [] : null;
    try { return trimmed.split('/').map(decodeSegment); } catch { return null; }
}

function specificity(left, right) {
    // At each position a literal segment outranks a parameter.
    for (let i = 0; i < Math.min(left.segments.length, right.segments.length); i++) {
        const a = left.segments[i].kind === 'static';
        const b = right.segments[i].kind === 'static';
        if (a !== b) return a ? -1 : 1;
    }
    return right.segments.length - left.segments.length;
}

export function createRouteMatcher(routes) {
    if (!Array.isArray(routes)) throw new TypeError('Routes must be an array');
    const names = new Map(), patterns = new Set();
    const entries = routes.map(route => {
        if (typeof route.name !== 'string' || !route.name || names.has(route.name) || typeof route.load !== 'function') throw new TypeError('Routes need unique names and load functions');
        const segments = parsePattern(route.path);
        const shape = segments.map(s => s.kind === 'static' ? 's:' + s.value : ':').join('/');
        if (patterns.has(shape)) throw new TypeError('Ambiguous route pattern: ' + route.path);
        patterns.add(shape);
        if (route.meta?.guards != null && (!Array.isArray(route.meta.guards) || route.meta.guards.some(name => typeof name !== 'string' || !name))) throw new TypeError('Route guard names must be an array of strings');
        const meta = Object.freeze({ requiresAuth: false, requiresWorkspace: false, ...route.meta, guards: Object.freeze([...(route.meta?.guards || [])]) });
        if (meta.requiresWorkspace && !meta.requiresAuth) throw new TypeError('Workspace routes must require authentication');
        const entry = { route: Object.freeze({ ...route, meta }), segments };
        names.set(route.name, entry);
        return entry;
    }).sort(specificity);

    function match(pathname) {
        const segments = pathSegments(pathname);
        if (!segments) return null;
        for (const { route, segments: pattern } of entries) {
            if (segments.length !== pattern.length) continue;
            const params = Object.create(null);
            let valid = true;
            for (let i = 0; i < pattern.length; i++) {
                const part = pattern[i];
                if (part.kind === 'static' && part.value !== segments[i]) { valid = false; break; }
                if (part.kind === 'param') params[part.value] = segments[i];
            }
            if (valid) return { route, params: Object.freeze(params) };
        }
        return null;
    }

    function path(name, { params = {}, query, hash } = {}) {
        const entry = names.get(name);
        if (!entry) throw new RangeError('Unknown route: ' + name);
        const pieces = entry.segments.map(segment => {
            if (segment.kind === 'static') return segment.value;
            if (!Object.hasOwn(params, segment.value)) throw new TypeError('Missing route parameter: ' + segment.value);
            const value = params[segment.value];
            if (typeof value !== 'string' && !(typeof value === 'number' && Number.isFinite(value))) throw new TypeError('Invalid route parameter');
            const string = String(value);
            if (!string || string === '.' || string === '..' || UNSAFE_SEGMENT.test(string)) throw new TypeError('Invalid route parameter');
            return encodeURIComponent(string);
        });
        const qs = new URLSearchParams(query);
        const fragment = hash == null || hash === '' ? '' : '#' + encodeURIComponent(String(hash).replace(/^#/, ''));
        return '/' + pieces.join('/') + (qs.size ? '?' + qs.toString() : '') + fragment;
    }

    return Object.freeze({ match, path });
}
