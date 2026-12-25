import { el } from '../../utils/ui-dom.js';

export function createAuthLayout({ title, description, content, footer, wide = false }) {
    const brand = el('div', { className: 'cf-auth-brand' },
        el('span', { className: 'cf-auth-brand__mark', text: 'C', attrs: { 'aria-hidden': 'true' } }),
        el('span', { text: 'CampaignFlow' }));
    const aside = el('aside', { className: 'cf-auth-aside' }, brand,
        el('div', { className: 'cf-auth-aside__copy' },
            el('h2', { text: 'Make every campaign count.' }),
            el('p', { text: 'Plan campaigns, organize work and manage your agency in one place.' })));
    const formArea = el('section', { className: 'cf-auth-content' },
        el('div', { className: 'cf-auth-panel' + (wide ? ' cf-auth-panel--wide' : '') },
            el('header', { className: 'cf-auth-panel__header' }, el('h1', { text: title }), el('p', { text: description })),
            content,
            footer ? el('footer', { className: 'cf-auth-panel__footer' }, footer) : null));
    return el('main', { className: 'cf-auth-shell' }, aside, formArea);
}
