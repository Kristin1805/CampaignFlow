import { internalUrl, isApplicationPath } from './route-matcher.js';

export function createBrowserPlatform(win = window, doc = document) {
    const origin = win.location.origin;

    function subscribe(listener) {
        const onPop = () => listener({ type: 'pop' });
        function onClick(event) {
            if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            const anchor = event.target?.closest?.('a[href]');
            if (!anchor || anchor.hasAttribute('download') || anchor.hasAttribute('data-native-link') ||
                (anchor.target && anchor.target.toLowerCase() !== '_self') || anchor.relList?.contains('external')) return;
            const raw = anchor.getAttribute('href');
            if (!raw || raw.startsWith('#')) return;
            let url;
            try {
                url = new URL(anchor.href, origin);
                if (url.origin !== origin || !['http:', 'https:'].includes(url.protocol) || !isApplicationPath(url.pathname)) return;
                // Validate the normalized URL before handing it to the router.
                internalUrl(url.pathname + url.search + url.hash, origin);
            } catch { return; }
            if (url.pathname === win.location.pathname && url.search === win.location.search && url.hash) return;
            event.preventDefault();
            listener({ type: 'navigate', url: url.pathname + url.search + url.hash });
        }
        win.addEventListener('popstate', onPop);
        doc.addEventListener('click', onClick);
        return () => { win.removeEventListener('popstate', onPop); doc.removeEventListener('click', onClick); };
    }

    function scroll({ source, hash }) {
        if (hash) {
            let id;
            try { id = decodeURIComponent(hash.slice(1)); } catch { return; }
            doc.getElementById(id)?.scrollIntoView();
        } else if (source !== 'pop' && source !== 'refresh') win.scrollTo({ top: 0, left: 0, behavior: 'instant' });
    }

    return Object.freeze({
        origin,
        read: () => new URL(win.location.href),
        write: (url, { replace = false } = {}) => win.history[replace ? 'replaceState' : 'pushState'](null, '', url),
        subscribe,
        setTitle: title => { doc.title = title; },
        scroll
    });
}
