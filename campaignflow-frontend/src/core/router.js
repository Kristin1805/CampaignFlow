import { createRouteMatcher, internalUrl, isApplicationPath } from './route-matcher.js';
import { createPageScope } from './page-lifecycle.js';

export function classifyError(error) {
    if (error?.kind === 'network' || error?.kind === 'timeout' || error?.status === 503) return 503;
    if ([401, 403, 404, 429].includes(error?.status)) return error.status;
    return 500;
}

export function createRouter({ routes, platform, view, store, preferences, auth, workspace, onError = error => console.error('CampaignFlow navigation failed', error?.name || 'Error'), maxRedirects = 8 }) {
    const matcher = createRouteMatcher(routes);
    const guards = new Map();
    const before = new Set();
    let subscribed = null;
    let activeScope = null;
    let leaveGuard = null;
    let current = null;
    let startTask = null;
    let pending = null;
    let running = false;

    const logError = error => { try { onError(error); } catch { /* diagnostics must not break navigation */ } };
    const relative = url => url.pathname + url.search + url.hash;
    function parse(value) {
        const url = internalUrl(value, platform.origin);
        if (!isApplicationPath(url.pathname)) throw new TypeError('URL is outside the application routes');
        return url;
    }

    function resolve(value) {
        try {
            const url = parse(value);
            return matcher.match(url.pathname);
        } catch { return null; }
    }

    function registerGuard(name, guard) {
        if (typeof name !== 'string' || !name || typeof guard !== 'function' || guards.has(name)) throw new TypeError('A unique named guard is required');
        guards.set(name, guard);
        return () => { if (guards.get(name) === guard) guards.delete(name); };
    }

    function beforeEach(guard) {
        if (typeof guard !== 'function') throw new TypeError('Guard must be a function');
        before.add(guard);
        return () => before.delete(guard);
    }

    async function checkGuards(context) {
        const { meta } = context.route;
        const names = new Set([
            ...(meta.requiresAuth ? ['authentication'] : []),
            ...(meta.requiresWorkspace ? ['workspace'] : []),
            ...meta.guards
        ]);
        // Required route guards fail closed if they have not been implemented.
        for (const name of names) if (!guards.has(name)) return { status: 403 };
        for (const guard of [...before, ...[...names].map(name => guards.get(name))]) {
            if (!context.scope.active()) return { stale: true };
            const result = await guard(context);
            if (!context.scope.active()) return { stale: true };
            if (result === true) continue;
            if (result && typeof result.redirect === 'string') return { redirect: result.redirect };
            if (result && [401, 403, 404, 429, 503].includes(result.status)) return { status: result.status };
            return { status: 403 };
        }
        return true;
    }

    function showFailure(scope, status, url, cause) {
        if (!scope.active() || activeScope !== scope) return { status: 'stale' };
        current = null;
        scope.dispose();
        // Cleanup may itself trigger a navigation.
        if (activeScope !== scope) return { status: 'stale' };
        activeScope = null;
        platform.setTitle(view.errorTitle?.(status) || 'CampaignFlow');
        view.error({ status, retry: () => refresh(), url: relative(url) });
        view.finish?.({ focus: true, hash: '' });
        if (cause && status === 500) logError(cause);
        return { status: 'error', code: status };
    }

    async function transition(url, { source = 'initial' } = {}) {
        if (!running) return { status: 'stopped' };
        const scope = createPageScope({ onError: logError });
        const previous = activeScope;
        leaveGuard = null;
        activeScope = scope;
        current = null;
        previous?.dispose();
        if (!scope.active() || activeScope !== scope) { scope.dispose(); return { status: 'stale' }; }
        view.loading({ route: matcher.match(url.pathname)?.route });
        try {
            const visited = new Set();
            let redirects = 0;
            while (true) {
                if (!scope.active()) return { status: 'stale' };
                const destination = relative(url);
                if (visited.has(destination) || redirects > maxRedirects) throw new Error('Navigation redirect loop');
                visited.add(destination);
                const match = matcher.match(url.pathname);
                if (!match) return showFailure(scope, 404, url);
                const { route, params } = match;
                const routeContext = Object.freeze({
                    route, params, query: new URLSearchParams(url.search), hash: url.hash,
                    url: destination, scope, signal: scope.signal, store, preferences, auth, workspace, resolve,
                    navigate, link: matcher.path, refresh,
                    setBeforeLeave: guard => {
                        if (typeof guard !== 'function') throw new TypeError('Leave guard must be a function');
                        if (activeScope === scope && scope.active()) leaveGuard = guard;
                    }
                });
                const decision = await checkGuards(routeContext);
                if (!scope.active()) return { status: 'stale' };
                if (decision !== true) {
                    if (decision.stale) return { status: 'stale' };
                    if (typeof decision.redirect === 'string') {
                        url = parse(decision.redirect);
                        redirects++;
                        if (visited.has(relative(url)) || redirects > maxRedirects) throw new Error('Navigation redirect loop');
                        platform.write(relative(url), { replace: true });
                        continue;
                    }
                    return showFailure(scope, decision.status, url);
                }
                // Lazy module loading begins only after all route guards approve.
                const page = await route.load();
                if (!scope.active()) return { status: 'stale' };
                if (typeof page?.mount !== 'function') throw new TypeError('Page module must export mount(context)');
                const host = view.page(routeContext);
                const context = Object.freeze({ ...routeContext, root: host });
                const cleanup = await page.mount(context);
                if (typeof cleanup === 'function') scope.onCleanup(cleanup);
                else if (cleanup != null) throw new TypeError('Page mount must return a cleanup function or undefined');
                if (!scope.active()) return { status: 'stale' };
                const title = typeof route.title === 'function' ? route.title(context) : route.title || route.name;
                platform.setTitle(title + ' | CampaignFlow');
                current = Object.freeze({ name: route.name, path: relative(url), params, meta: route.meta });
                view.finish?.({ focus: source !== 'initial', hash: url.hash });
                platform.scroll?.({ source, hash: url.hash });
                return { status: 'rendered', name: route.name };
            }
        } catch (error) {
            if (!scope.active()) return { status: 'stale' };
            return showFailure(scope, classifyError(error), url, error);
        }
    }

    function begin(url, options) {
        const entry = { destination: relative(url), promise: null };
        pending = entry;
        entry.promise = transition(url, options).finally(() => { if (pending === entry) pending = null; });
        return entry.promise;
    }

    function navigate(value, { replace = false, force = false } = {}) {
        if (!running) return Promise.resolve({ status: 'stopped' });
        const url = parse(value);
        const destination = relative(url);
        const existing = relative(platform.read());
        if (!force && destination === existing && current?.path === destination) return Promise.resolve({ status: 'unchanged' });
        if (!force && destination === existing && pending?.destination === destination && pending.promise) return pending.promise;
        if (leaveGuard && leaveGuard() === false) return Promise.resolve({ status: 'cancelled' });
        if (destination !== existing) platform.write(destination, { replace });
        return begin(url, { source: replace ? 'replace' : 'push' });
    }

    function refresh() {
        return begin(platform.read(), { source: 'refresh' });
    }

    function start() {
        if (running) return startTask;
        running = true;
        subscribed = platform.subscribe(event => {
            try {
                // Preserve a dirty editor when the user cancels Back/Forward.
                if (event.type === 'pop' && current && leaveGuard && leaveGuard() === false) {
                    platform.write(current.path, { replace: false });
                    return;
                }
                const task = event.type === 'pop' ? begin(platform.read(), { source: 'pop' }) : navigate(event.url);
                Promise.resolve(task).catch(logError);
            } catch (error) { logError(error); }
        });
        startTask = begin(platform.read());
        return startTask;
    }

    function stop() {
        if (!running) return;
        running = false;
        subscribed?.();
        subscribed = null;
        activeScope?.dispose();
        activeScope = null;
        leaveGuard = null;
        current = null;
        startTask = null;
        pending = null;
        view.clear?.();
    }

    return Object.freeze({ start, stop, navigate, refresh, link: matcher.path, resolve, registerGuard, beforeEach, getCurrent: () => current });
}
