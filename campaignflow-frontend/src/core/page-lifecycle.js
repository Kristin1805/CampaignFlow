export function createPageScope({ onError = error => console.error('CampaignFlow page cleanup failed', error?.name || 'Error') } = {}) {
    const controller = new AbortController();
    const cleanups = new Set();
    const latest = new Map();
    const shared = new Map();
    let disposed = false;

    const active = () => !disposed;
    function cleanup(fn) {
        try { fn(); } catch (error) { try { onError(error); } catch { /* isolate diagnostics */ } }
    }

    function onCleanup(fn) {
        if (typeof fn !== 'function') throw new TypeError('Cleanup must be a function');
        if (disposed) { cleanup(fn); return () => {}; }
        cleanups.add(fn);
        return () => cleanups.delete(fn);
    }

    function listen(target, event, handler, options) {
        if (!active()) return () => {};
        target.addEventListener(event, handler, options);
        const capture = typeof options === 'boolean' ? options : Boolean(options?.capture);
        const remove = () => target.removeEventListener(event, handler, capture);
        const untrack = onCleanup(remove);
        return () => { untrack(); remove(); };
    }

    function subscribe(store, listener, options) {
        if (!active()) return () => {};
        const unsubscribe = store.subscribe(listener, options);
        const untrack = onCleanup(unsubscribe);
        return () => { untrack(); unsubscribe(); };
    }

    function commit(callback) {
        if (!active()) return false;
        callback();
        return true;
    }

    async function runLatest(key, loader, render) {
        if (!active()) return { status: 'stale' };
        latest.get(key)?.abort();
        const job = new AbortController();
        latest.set(key, job);
        const isCurrent = () => active() && !job.signal.aborted && latest.get(key) === job;
        try {
            const value = await loader(job.signal);
            if (!isCurrent()) return { status: 'stale' };
            render?.(value);
            return { status: 'success', value };
        } catch (error) {
            if (!isCurrent()) return { status: 'stale' };
            throw error;
        } finally {
            if (latest.get(key) === job) latest.delete(key);
        }
    }

    function once(key, loader) {
        if (!active()) return Promise.reject(controller.signal.reason);
        if (shared.has(key)) return shared.get(key);
        // Only deduplicate in-flight read operations, not writes or persistent data.
        const task = Promise.resolve().then(() => {
            controller.signal.throwIfAborted();
            return loader(controller.signal);
        }).then(value => { controller.signal.throwIfAborted(); return value; }).finally(() => { if (shared.get(key) === task) shared.delete(key); });
        shared.set(key, task);
        return task;
    }

    function dispose() {
        if (disposed) return;
        disposed = true;
        controller.abort();
        for (const job of latest.values()) job.abort();
        latest.clear();
        shared.clear();
        for (const fn of [...cleanups].reverse()) cleanup(fn);
        cleanups.clear();
    }

    return Object.freeze({ signal: controller.signal, active, onCleanup, listen, subscribe, commit, runLatest, once, dispose });
}
