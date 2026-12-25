import { el, choice } from '../../utils/ui-dom.js';

export function createAlert({ title, message, tone = 'info' } = {}) {
    const variant = choice(tone, ['info', 'success', 'warning', 'danger'], 'info');
    return el('div', { className: `cf-alert cf-alert--${variant}`, attrs: { role: variant === 'danger' ? 'alert' : 'status' } }, title && el('strong', { text: title }), el('div', { text: message }));
}

export function createSpinner({ label = 'Loading…' } = {}) {
    return el('div', { className: 'cf-spinner', attrs: { role: 'status' } }, el('span', { className: 'cf-spinner__ring', attrs: { 'aria-hidden': 'true' } }), el('span', { text: label }));
}

export function createSkeleton({ lines = 3 } = {}) {
    const element = el('div', { className: 'cf-skeleton', attrs: { 'aria-hidden': 'true' } });
    const count = Number.isFinite(lines) ? Math.min(20, Math.max(1, Math.floor(lines))) : 3;
    for (let i = 0; i < count; i++) element.append(el('span', { className: 'cf-skeleton__line' }));
    return element;
}

export function createEmptyState({ title = 'Nothing here yet', message, action } = {}) {
    return el('div', { className: 'cf-empty' }, el('span', { className: 'cf-empty__mark', text: '—', attrs: { 'aria-hidden': 'true' } }), el('h3', { text: title }), message && el('p', { text: message }), action);
}

export function createErrorState({ title = 'Something went wrong', message = 'Please try again.', action } = {}) {
    return el('div', { className: 'cf-empty cf-empty--error', attrs: { role: 'alert' } }, el('h3', { text: title }), el('p', { text: message }), action);
}
