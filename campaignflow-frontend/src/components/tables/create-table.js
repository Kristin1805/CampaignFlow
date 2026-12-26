import { el, appendContent } from '../../utils/ui-dom.js';

export function createTable({ caption, columns = [], rows = [], emptyMessage = 'No records found.', sort = null, onSort } = {}) {
    if (!caption || !columns.length) throw new TypeError('Tables need a caption and columns');
    const region = el('div', { className: 'cf-table-region', attrs: { role: 'region', 'aria-label': caption, tabindex: '0' } });
    const table = el('table', { className: 'cf-table' }, el('caption', { className: 'cf-sr-only', text: caption }));
    const headRow = el('tr');
    for (const column of columns) {
        const header = el('th', { attrs: { scope: 'col' } });
        if (column.sortable && onSort) {
            const active = sort?.key === column.key && ['asc', 'desc'].includes(sort.direction);
            if (active) header.setAttribute('aria-sort', sort.direction === 'asc' ? 'ascending' : 'descending');
            const button = el('button', { className: 'cf-table__sort', attrs: { type: 'button' } }, column.label, el('span', { text: active ? (sort.direction === 'asc' ? '↑' : '↓') : '↕', attrs: { 'aria-hidden': 'true' } }));
            button.addEventListener('click', () => onSort(column.key, active && sort.direction === 'asc' ? 'desc' : 'asc'));
            header.append(button);
        } else header.textContent = String(column.label);
        headRow.append(header);
    }
    const body = el('tbody');
    for (const row of rows) {
        const tr = el('tr');
        for (const column of columns) {
            const td = el(column.rowHeader ? 'th' : 'td', { attrs: { scope: column.rowHeader ? 'row' : null } });
            appendContent(td, column.render ? column.render(row) : String(row[column.key] ?? '—'));
            tr.append(td);
        }
        body.append(tr);
    }
    if (!rows.length) body.append(el('tr', {}, el('td', { className: 'cf-table__empty', text: emptyMessage, attrs: { colspan: columns.length } })));
    table.append(el('thead', {}, headRow), body);
    region.append(table);
    return region;
}
