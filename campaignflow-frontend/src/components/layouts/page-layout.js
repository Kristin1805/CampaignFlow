import { el } from '../../utils/ui-dom.js';

export function pageHeading({ title, description, actions } = {}) {
    return el('header', { className: 'cf-page-heading' },
        el('div', { className: 'cf-page-heading__copy' }, el('h1', { text: title }), description && el('p', { text: description })),
        actions && el('div', { className: 'cf-page-heading__actions' }, actions));
}
