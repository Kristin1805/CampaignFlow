function snapshot(value) {
    // State is JSON-like data only. Do not retain DOM nodes, functions, tokens or mutable objects.
    const seen = new WeakSet();
    function copy(item) {
        if (item === null || typeof item === 'string' || typeof item === 'boolean' || (typeof item === 'number' && Number.isFinite(item))) return item;
        if (typeof item !== 'object' || (!Array.isArray(item) && ![Object.prototype, null].includes(Object.getPrototypeOf(item)))) throw new TypeError('Store values must be finite JSON-like data');
        if (seen.has(item)) throw new TypeError('Circular object references are not supported');
        seen.add(item);
        let result;
        if (Array.isArray(item)) result = item.map(copy);
        else result = Object.fromEntries(Object.entries(item).map(([key, val]) => [key, copy(val)]));
        seen.delete(item);
        return Object.freeze(result);
    }
    if (!value || Array.isArray(value) || typeof value !== 'object') throw new TypeError('Store root must be an object');
    return copy(value);
}

export function createStore(initial, { onListenerError = error => console.error('CampaignFlow state listener failed', error?.name || 'Error') } = {}) {
    const defaults = snapshot(initial);
    let state = defaults;
    const listeners = new Set();
    const queue = [];
    let notifying = false;

    function subscribe(listener, { immediate = false, selector = value => value, equals = Object.is } = {}) {
        if (typeof listener !== 'function' || typeof selector !== 'function' || typeof equals !== 'function') throw new TypeError('Invalid subscriber');
        const subscriber = { listener, selector, equals, selected: selector(state), active: true };
        listeners.add(subscriber);
        const unsubscribe = () => { subscriber.active = false; listeners.delete(subscriber); };
        if (immediate) {
            try { listener(subscriber.selected, undefined, state); } catch (error) { unsubscribe(); throw error; }
        }
        return unsubscribe;
    }

    function publish(next) {
        const previous = state;
        state = next;
        queue.push({ next, previous });
        if (notifying) return state;
        notifying = true;
        try {
            while (queue.length) {
                const event = queue.shift();
                for (const sub of [...listeners]) {
                    if (!sub.active) continue;
                    try {
                        const value = sub.selector(event.next);
                        if (!sub.equals(value, sub.selected)) {
                            const old = sub.selected;
                            sub.selected = value;
                            sub.listener(value, old, event.next);
                        }
                    } catch (error) { try { onListenerError(error); } catch { /* isolate diagnostics */ } }
                }
            }
        } finally { notifying = false; }
        return state;
    }

    function update(updater) {
        const result = typeof updater === 'function' ? updater(state) : updater;
        if (result === state) return state;
        if (!result || typeof result !== 'object' || Array.isArray(result)) throw new TypeError('Store update must return an object');
        // Clone only changed top-level slices to preserve identity for selector subscriptions.
        const validated = snapshot(result);
        const next = Object.freeze(Object.fromEntries(Object.entries(validated).map(([key, value]) => [key, result[key] === state[key] && Object.hasOwn(state, key) ? state[key] : value])));
        const keys = Object.keys(next);
        if (keys.length === Object.keys(state).length && keys.every(key => Object.hasOwn(state, key) && Object.is(next[key], state[key]))) return state;
        return publish(next);
    }

    return Object.freeze({ getState: () => state, update, patch: values => update(previous => ({ ...previous, ...values })), reset: () => update(defaults), subscribe });
}
