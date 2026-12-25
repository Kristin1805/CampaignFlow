// Cross-tab messages are only hints to recheck the backend; they contain no identity or session token.
export function createSessionMonitor({ auth, win = globalThis.window, doc = globalThis.document, Channel = globalThis.BroadcastChannel, now = Date.now, cooldownMs = 10000 } = {}) {
    let channel = null;
    let started = false;
    let last = -Infinity;
    function recheck(force = false) {
        if (!started || (!force && doc?.visibilityState === 'hidden')) return;
        const time = now();
        if (!force && time - last < cooldownMs) return;
        last = time;
        void auth.revalidate().catch(() => {});
    }
    const onFocus = () => recheck();
    const onVisible = () => { if (doc.visibilityState === 'visible') recheck(); };
    const onPageShow = event => { if (event.persisted) recheck(true); };
    const onMessage = event => { if (event.data === 'session-changed') recheck(true); };

    function start() {
        if (started) return;
        started = true;
        last = now();
        win?.addEventListener('focus', onFocus);
        win?.addEventListener('pageshow', onPageShow);
        doc?.addEventListener('visibilitychange', onVisible);
        try {
            if (typeof Channel === 'function') {
                channel = new Channel('campaignflow-session-v1');
                channel.addEventListener('message', onMessage);
            }
        } catch { channel = null; }
    }
    function announce() { try { channel?.postMessage('session-changed'); } catch { /* optional signal */ } }
    function stop() {
        if (!started) return;
        started = false;
        win?.removeEventListener('focus', onFocus);
        win?.removeEventListener('pageshow', onPageShow);
        doc?.removeEventListener('visibilitychange', onVisible);
        if (channel) { channel.removeEventListener('message', onMessage); channel.close(); channel = null; }
    }
    return Object.freeze({ start, stop, announce });
}
