import { createSessionStatus } from '../components/layouts/session-status.js';

// Temporary adapter for the fixed, trusted CF-012 demo templates only.
// New pages must create DOM nodes, never interpolate API data into HTML strings.
export function legacyPage(renderPage, renderSidebar) {
    if (typeof renderPage !== 'function') throw new TypeError('Missing CF-012 page renderer');
    return {
        mount(context) {
            const { root } = context;
            const sidebar = renderSidebar ? renderSidebar() : '';
            const page = renderPage();
            if (typeof sidebar !== 'string' || typeof page !== 'string') throw new TypeError('Legacy renderers must return static HTML strings');
            root.classList.add('cf-route-host--legacy');
            root.innerHTML = sidebar + page;
            root.prepend(createSessionStatus(context));
        }
    };
}
