let generation = 0;
const listeners = new Set();

export function getApiSessionGeneration() { return generation; }
export function advanceApiSessionGeneration() { return ++generation; }

export function subscribeApiUnauthorized(listener) {
    if (typeof listener !== 'function') throw new TypeError('Expected an unauthorized listener');
    listeners.add(listener);
    return () => listeners.delete(listener);
}

export function reportApiUnauthorized(context) {
    if (context.generation !== generation) return;
    for (const listener of [...listeners]) {
        if (context.generation !== generation) break;
        try { listener(context); } catch { /* observer must not change the original API error */ }
    }
}
