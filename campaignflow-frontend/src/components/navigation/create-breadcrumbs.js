import { el, internalHref } from '../../utils/ui-dom.js';

export function createBreadcrumbs({ items = [] } = {}) {
    const list = el('ol', { className: 'cf-breadcrumbs__list' });
    items.forEach((item, index) => {
        const current = index === items.length - 1;
        const child = !current && item.href ? el('a', { text: item.label, attrs: { href: internalHref(item.href) } }) : el('span', { text: item.label, attrs: { 'aria-current': current ? 'page' : null } });
        list.append(el('li', {}, child));
    });
    return el('nav', { className: 'cf-breadcrumbs', attrs: { 'aria-label': 'Breadcrumb' } }, list);
}
