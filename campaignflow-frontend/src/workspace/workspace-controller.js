import { clearWorkspaceState, setWorkspaceLoading, setWorkspaceReady, setWorkspaceUnavailable } from '../state/workspace-state.js';

const UUID = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i;
const ROLES = new Set(['admin', 'manager', 'member', 'guest']);
export const WORKSPACE_PAGE_SIZE = 20;
export const INITIAL_WORKSPACE_DIRECTORY = Object.freeze({ status: 'idle', page: 1, count: 0, items: Object.freeze([]), hasNext: false, hasPrevious: false });

export function parseWorkspace(value) {
    if (!value || typeof value.id !== 'string' || !UUID.test(value.id) || typeof value.name !== 'string' || !value.name.trim() || !ROLES.has(value.role)) {
        throw new TypeError('Invalid workspace response');
    }
    const result = { id: value.id, name: value.name, role: value.role };
    if (typeof value.timezone === 'string') result.timezone = value.timezone;
    if (Array.isArray(value.working_days) && value.working_days.every(day => Number.isInteger(day) && day >= 0 && day <= 6)) result.working_days = value.working_days;
    if (Number.isInteger(value.working_hours_per_day) && value.working_hours_per_day >= 1 && value.working_hours_per_day <= 24) result.working_hours_per_day = value.working_hours_per_day;
    return result;
}

export function parseWorkspacePage(value, page) {
    if (!Number.isSafeInteger(page) || page < 1 || !value || !Number.isSafeInteger(value.count) || value.count < 0 ||
        !Array.isArray(value.results) || value.results.length > WORKSPACE_PAGE_SIZE || value.results.length > value.count ||
        (value.next !== null && typeof value.next !== 'string') || (value.previous !== null && typeof value.previous !== 'string')) {
        throw new TypeError('Invalid paginated workspace response');
    }
    const items = value.results.map(parseWorkspace);
    if (new Set(items.map(item => item.id)).size !== items.length) throw new TypeError('Duplicate workspace IDs');
    // Never follow arbitrary absolute pagination URLs returned by an API. Request bounded page numbers.
    return { status: 'ready', page, count: value.count, items, hasNext: value.next !== null, hasPrevious: page > 1 && value.previous !== null };
}

export function createWorkspaceController({ store, api, onContextChange = () => {} }) {
    let listJob = null, selectJob = null, disposed = false;
    const userId = () => store.getState().auth.status === 'authenticated' ? store.getState().auth.user.id : null;
    const directory = () => store.getState().workspaceDirectory || INITIAL_WORKSPACE_DIRECTORY;
    const setDirectory = value => store.patch({ workspaceDirectory: value });
    const abort = job => job?.controller.abort();
    const isCurrent = (job, active) => !disposed && active === job && !job.controller.signal.aborted && userId() === job.userId;
    function contextChanged() { try { onContextChange(); } catch { /* never expose internal diagnostics */ } }
    function reset() {
        abort(listJob); abort(selectJob);
        listJob = selectJob = null;
        setDirectory(INITIAL_WORKSPACE_DIRECTORY);
        clearWorkspaceState(store);
    }
    const unsubscribe = store.subscribe((id, previous) => { if (id !== previous) reset(); }, { selector: state => state.auth.status === 'authenticated' ? state.auth.user.id : null });

    function load(page = 1, { force = false } = {}) {
        if (disposed || !userId()) return Promise.resolve({ status: 'stale' });
        if (!Number.isSafeInteger(page) || page < 1) return Promise.reject(new TypeError('Invalid workspace page'));
        if (listJob?.page === page) return listJob.promise;
        if (!force && directory().status === 'ready' && directory().page === page) return Promise.resolve({ status: 'ready' });
        abort(listJob);
        const job = { controller: new AbortController(), userId: userId(), page, promise: null };
        listJob = job;
        setDirectory({ ...INITIAL_WORKSPACE_DIRECTORY, status: 'loading', page });
        job.promise = Promise.resolve().then(async () => {
            if (!isCurrent(job, listJob)) return { status: 'stale' };
            try {
                const payload = await api.list({ page, page_size: WORKSPACE_PAGE_SIZE }, { signal: job.controller.signal });
                if (!isCurrent(job, listJob)) return { status: 'stale' };
                setDirectory(parseWorkspacePage(payload, page));
                return { status: 'ready' };
            } catch (error) {
                if (!isCurrent(job, listJob)) return { status: 'stale' };
                setDirectory({ ...INITIAL_WORKSPACE_DIRECTORY, status: 'error', page, error: error?.status === 403 ? 'access' : 'load' });
                return { status: 'error' };
            } finally { if (listJob === job) listJob = null; }
        });
        return job.promise;
    }

    function select(id, { recheck = false, fromDetail = false, notify = true, signal } = {}) {
        if (disposed || !userId() || signal?.aborted) return Promise.resolve({ status: 'stale' });
        const before = store.getState().workspace;
        if (typeof id !== 'string' || !UUID.test(id) || (!fromDetail && !directory().items.some(item => item.id === id) && !(recheck && before.id === id))) return Promise.resolve({ status: 'not-listed' });
        if (selectJob?.id === id) return selectJob.promise;
        if (!recheck && before.status === 'ready' && before.id === id) return Promise.resolve({ status: 'ready' });
        abort(selectJob);
        const job = { controller: new AbortController(), userId: userId(), id, promise: null };
        selectJob = job;
        const verification = setWorkspaceLoading(store, id);
        // Route-owned silent selections must not commit after navigation or a logout.
        const cancel = () => {
            if (selectJob !== job) return;
            abort(job); selectJob = null;
            clearWorkspaceState(store);
        };
        signal?.addEventListener('abort', cancel, { once: true });
        // Existing page scope must not survive the loss of its previously verified context.
        if (notify && before.status === 'ready') contextChanged();
        job.promise = Promise.resolve().then(async () => {
            if (!isCurrent(job, selectJob)) return { status: 'stale' };
            try {
                const verified = parseWorkspace(await api.detail(id, { signal: job.controller.signal }));
                if (!isCurrent(job, selectJob)) return { status: 'stale' };
                if (!setWorkspaceReady(store, verified, verification)) throw new TypeError('Unexpected workspace identity');
                if (notify) contextChanged();
                return { status: 'ready' };
            } catch (error) {
                if (!isCurrent(job, selectJob)) return { status: 'stale' };
                setWorkspaceUnavailable(store, verification);
                if (notify) contextChanged();
                return { status: 'error', code: [401,403,404,429].includes(error?.status) ? error.status : 503 };
            } finally { signal?.removeEventListener('abort', cancel); if (selectJob === job) selectJob = null; }
        });
        return job.promise;
    }

    function clear({ notify = true } = {}) {
        if (disposed) return;
        abort(selectJob); selectJob = null;
        const changed = store.getState().workspace.status !== 'unselected';
        clearWorkspaceState(store);
        if (notify && changed) contextChanged();
    }

    function invalidateDirectory() {
        if (disposed) return;
        abort(listJob); listJob = null;
        setDirectory(INITIAL_WORKSPACE_DIRECTORY);
    }
    function dispose() { if (disposed) return; disposed = true; unsubscribe(); reset(); }
    return Object.freeze({ load, select, selectFromDetail: (id, options = {}) => select(id, { ...options, fromDetail: true }), clear, invalidateDirectory, dispose, getDirectory: directory, getCurrent: () => store.getState().workspace });
}
