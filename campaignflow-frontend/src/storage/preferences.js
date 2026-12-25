const KEY = 'campaignflow.ui.preferences.v1';
const DEFAULTS = Object.freeze({ sidebarCollapsed: false, pageSize: 20 });
const PAGE_SIZES = new Set([10, 20, 25, 50, 100]);

function sanitize(data) {
    return {
        sidebarCollapsed: typeof data?.sidebarCollapsed === 'boolean' ? data.sidebarCollapsed : DEFAULTS.sidebarCollapsed,
        pageSize: PAGE_SIZES.has(data?.pageSize) ? data.pageSize : DEFAULTS.pageSize
    };
}

export function createPreferences({ storage } = {}) {
    function getStorage() {
        try { return storage ?? globalThis.localStorage; } catch { return null; }
    }
    let current = DEFAULTS;
    try { current = Object.freeze(sanitize(JSON.parse(getStorage()?.getItem(KEY) ?? 'null'))); } catch { /* storage may be disabled */ }
    function update(patch) {
        if (!patch || typeof patch !== 'object' || Object.keys(patch).some(key => !Object.hasOwn(DEFAULTS, key))) throw new TypeError('Unsupported preference');
        current = Object.freeze(sanitize({ ...current, ...patch }));
        try { getStorage()?.setItem(KEY, JSON.stringify(current)); } catch { /* keep memory preferences */ }
        return current;
    }
    function reset() {
        current = DEFAULTS;
        try { getStorage()?.removeItem(KEY); } catch { /* unavailable */ }
        return current;
    }
    return Object.freeze({ get: () => current, update, reset });
}
