import { NAVIGATION, activeNavigation } from '../../config/navigation.js';
import { el } from '../../utils/ui-dom.js';
import { shellIcon } from './shell-icon.js';

export function createAppSidebar() {
    const links = new Map();
    const brand = el('a', { className: 'cf-shell-brand', attrs: { href: '/', 'aria-label': 'CampaignFlow home' } },
        el('span', { className: 'cf-shell-brand__mark', text: 'C', attrs: { 'aria-hidden': 'true' } }),
        el('span', { className: 'cf-shell-brand__name', text: 'CampaignFlow' }));
    const sections = NAVIGATION.map(group => el('div', { className: 'cf-shell-nav__section' },
        el('p', { className: 'cf-shell-nav__heading', text: group.label }),
        ...group.items.map(item => {
            const link = el('a', { className: 'cf-shell-nav__link', attrs: { href: item.path, title: item.label, 'aria-label': item.label } }, shellIcon(item.icon), el('span', { className: 'cf-shell-nav__label', text: item.label }));
            links.set(item.name, link);
            return link;
        })));
    const nav = el('nav', { className: 'cf-shell-nav', attrs: { 'aria-label': 'Main navigation' } }, sections);
    const element = el('aside', { className: 'cf-shell-sidebar', attrs: { id: 'cf-app-sidebar' } }, brand, nav);
    function update(route) {
        const active = activeNavigation(route)?.name;
        for (const [name, link] of links) {
            link.classList.toggle('is-active', name === active);
            if (name === active) link.setAttribute('aria-current', 'page');
            else link.removeAttribute('aria-current');
        }
    }
    return { element, update };
}
