import { createButton } from '../../components/ui.js';
import { el } from '../../utils/ui-dom.js';

const ERRORS = Object.freeze({
    401: { title: 'Authentication required', message: 'You need an active session to access this page.' },
    403: { title: 'Access denied', message: 'You do not have permission to access this page.' },
    404: { title: 'Page not found', message: 'The requested page does not exist or is no longer available.' },
    429: { title: 'Too many requests', message: 'Please wait a moment before trying again.' },
    503: { title: 'Service unavailable', message: 'The service could not be reached. Check your connection and try again.' },
    500: { title: 'Something went wrong', message: 'The page could not be loaded. Please try again.' }
});
export function errorTitle(status) {
    return (ERRORS[status] || ERRORS[500]).title;
}

export function createRouteError({ status = 500, retry }) {
    const { title, message } = ERRORS[status] || ERRORS[500];
    const actions = el('div', { className: 'cf-route-error__actions' }, el('a', { className: 'cf-button cf-button--outline', text: 'Go to dashboard', attrs: { href: '/' } }));
    if ([500, 503, 429].includes(status) && retry) actions.append(createButton({ label: 'Try again', onClick: () => { void retry(); } }));
    return el('main', { className: 'cf-route-error' },
        el('div', { className: 'cf-route-error__content' },
            el('span', { className: 'cf-route-error__code', text: String(status) }),
            el('h1', { text: title }), el('p', { className: 'cf-muted', text: message }), actions));
}
