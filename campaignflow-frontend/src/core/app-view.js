import { createSpinner } from '../components/ui.js';
import { el } from '../utils/ui-dom.js';
import { createRouteError, errorTitle } from '../pages/errors/error-page.js';

export function createAppView(root) {
    if (!root || typeof root.replaceChildren !== 'function') throw new TypeError('Application root is required');
    let host = null;
    function loading() {
        host = null;
        root.setAttribute('aria-busy', 'true');
        root.replaceChildren(el('main', { className: 'cf-route-loading' }, createSpinner({ label: 'Loading page…' })));
    }
    function page() {
        root.removeAttribute('aria-busy');
        // Dedicated host prevents detached, outdated asynchronous pages from writing to the next page.
        host = el('div', { className: 'cf-route-host', attrs: { tabindex: '-1' } });
        root.replaceChildren(host);
        return host;
    }
    function error(details) {
        root.removeAttribute('aria-busy');
        host = createRouteError(details);
        host.tabIndex = -1;
        root.replaceChildren(host);
    }
    function finish({ focus }) {
        if (!focus || !host) return;
        const heading = host.querySelector('h1') || host;
        if (!heading.hasAttribute('tabindex')) heading.tabIndex = -1;
        heading.focus({ preventScroll: true });
    }
    return Object.freeze({
        loading, page, error, finish,
        errorTitle: status => errorTitle(status) + ' | CampaignFlow',
        clear: () => { host = null; root.removeAttribute('aria-busy'); root.replaceChildren(); }
    });
}
