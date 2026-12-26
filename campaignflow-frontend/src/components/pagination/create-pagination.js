import { el } from '../../utils/ui-dom.js';
import { createButton } from '../buttons/create-button.js';

export function pageWindow(page, totalPages) {
    if (!Number.isSafeInteger(totalPages) || totalPages < 0 || !Number.isSafeInteger(page) || page < 1 || page > Math.max(1, totalPages)) throw new RangeError('Invalid pagination values');
    if (!totalPages) return [];
    const start = Math.max(1, Math.min(page - 2, totalPages - 4));
    const end = Math.min(totalPages, start + 4);
    const result = [];
    if (start > 1) result.push(1);
    if (start > 2) result.push('left-gap');
    for (let p = start; p <= end; p++) result.push(p);
    if (end < totalPages - 1) result.push('right-gap');
    if (end < totalPages) result.push(totalPages);
    return result;
}

export function createPagination({ page = 1, totalPages = 0, onChange } = {}) {
    const pages = pageWindow(page, totalPages);
    const element = el('nav', { className: 'cf-pagination', attrs: { 'aria-label': 'Pagination' } });
    if (!totalPages) return element;
    const button = (label, target, disabled = false, current = false) => {
        const node = createButton({ label, variant: current ? 'primary' : 'outline', disabled, onClick: () => { if (!current) onChange?.(target); } });
        if (current) node.setAttribute('aria-current', 'page');
        if (typeof target === 'number' && /^\d+$/.test(label)) node.setAttribute('aria-label', `Page ${target}`);
        return node;
    };
    element.append(button('Previous', page - 1, page === 1));
    for (const value of pages) element.append(typeof value === 'string' ? el('span', { text: '…', attrs: { 'aria-hidden': 'true' } }) : button(String(value), value, false, value === page));
    element.append(button('Next', page + 1, page === totalPages));
    return element;
}
