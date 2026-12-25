import { createSpinner } from '../components/ui.js';
import { el } from '../utils/ui-dom.js';
import { createRouteError, errorTitle } from '../pages/errors/error-page.js';
import { createAppShell } from '../components/layouts/app-shell.js';

export function createAppView(root, dependencies = {}) {
    if (!root || typeof root.replaceChildren !== 'function') throw new TypeError('Application root is required');
    let host = null, shell = null;
    const verifiedUser = () => {
        const auth = dependencies.store?.getState().auth;
        return auth?.status === 'authenticated' ? auth.user.id : null;
    };
    function destroyShell() { shell?.dispose(); shell = null; }
    function keepShell(route) {
        return Boolean(shell && route?.meta?.requiresAuth && route?.meta?.layout !== 'onboarding' && verifiedUser() && verifiedUser() === shell.userId);
    }
    function loading({ route } = {}) {
        host = null;
        root.setAttribute('aria-busy', 'true');
        const pending = el('div', { className: 'cf-route-loading' }, createSpinner({ label: 'Loading page…' }));
        if (keepShell(route)) shell.setContent(pending, route);
        else { destroyShell(); root.replaceChildren(pending); }
    }
    function page(context) {
        root.removeAttribute('aria-busy');
        const protectedRoute = context?.route?.meta?.requiresAuth;
        if (protectedRoute && !verifiedUser()) throw new Error('Verified user required for protected layout');
        const inShell = protectedRoute && context.route.meta.layout !== 'onboarding';
        // Dedicated hosts prevent detached asynchronous pages from modifying a later page.
        host = el(inShell ? 'main' : 'div', { className: 'cf-route-host', attrs: { tabindex: '-1', ...(inShell ? { id: 'cf-page-main' } : {}) } });
        if (inShell) {
            if (!keepShell(context.route)) {
                destroyShell();
                shell = createAppShell({ ...dependencies, navigate: context.navigate });
                root.replaceChildren(shell.element);
            }
            shell.setContent(host, context.route);
        } else {
            destroyShell();
            root.replaceChildren(host);
        }
        return host;
    }
    function error(details) {
        root.removeAttribute('aria-busy');
        destroyShell();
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
    return Object.freeze({ loading, page, error, finish,
        errorTitle: status => errorTitle(status) + ' | CampaignFlow',
        clear: () => { destroyShell(); host = null; root.removeAttribute('aria-busy'); root.replaceChildren(); }
    });
}
