import { el } from '../../utils/ui-dom.js';

export function createCard({ title, description, content, footer } = {}) {
    const card = el('section', { className: 'cf-card' });
    if (title || description) card.append(el('header', { className: 'cf-card__header' }, title && el('h2', { className: 'cf-card__title', text: title }), description && el('p', { className: 'cf-muted', text: description })));
    card.append(el('div', { className: 'cf-card__body' }, content));
    if (footer != null) card.append(el('footer', { className: 'cf-card__footer' }, footer));
    return card;
}
