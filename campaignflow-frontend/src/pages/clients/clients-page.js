import { el } from '../../utils/ui-dom.js';
import { createAlert, createBadge, createButton, createEmptyState, createInput, createSelect, createSpinner, createTable } from '../../components/ui.js';
import { pageHeading } from '../../components/layouts/page-layout.js';
import { clientApi } from '../../services/clients.js';
import { CLIENT_NAME_LIMIT, clientDateLabel, clientError, readClientFilters } from '../../utils/client-data.js';
import { bindClientContext } from './client-context.js';
import { clientAction, clientLink } from './client-links.js';

export function mount(context) {
    const { root, navigate } = context;
    const access = bindClientContext(context);
    const { scope, workspaceId, canManage } = access;
    const filters = readClientFilters(context.query);
    const add = () => canManage && clientAction('New client', clientLink(context, 'client-new'), 'primary');
    const search = createInput({ label: 'Search clients', name: 'search', type: 'search', value: filters.search, maxLength: CLIENT_NAME_LIMIT * 2, placeholder: 'Search by client name' });
    const status = createSelect({ label: 'Status', name: 'include_archived', value: filters.includeArchived ? 'all' : 'active', options: [
        { value: 'active', label: 'Active only' }, { value: 'all', label: 'All (including archived)' }
    ] });
    const results = el('div', { className: 'cf-client-results' });
    const summary = el('p', { className: 'cf-muted', attrs: { 'aria-live': 'polite' } });
    const go = next => { if (access.active()) return navigate(clientLink(context, 'clients', null, next)); };
    const reset = () => {
        if (!access.active()) return;
        search.control.value = ''; status.control.value = 'active';
        return go({ search: '', includeArchived: false, page: 1 });
    };
    const form = el('form', { className: 'cf-client-filters' }, search.element, status.element,
        el('div', { className: 'cf-client-filter-actions' }, createButton({ label: 'Apply filters', type: 'submit' }), createButton({ label: 'Clear', variant: 'ghost', onClick: () => void reset() })));
    scope.listen(form, 'submit', event => { event.preventDefault(); void go({ search: search.control.value.trim(), includeArchived: status.control.value === 'all', page: 1 }); });
    function render(data) {
        if (!access.active()) return;
        summary.textContent = `${data.count} ${data.count === 1 ? 'client' : 'clients'} · Page ${data.page}`;
        const pager = el('nav', { className: 'cf-client-pager', attrs: { 'aria-label': 'Client pages' } },
            createButton({ label: 'Previous', variant: 'outline', disabled: !data.hasPrevious, onClick: () => void go({ ...filters, page: data.page - 1 }) }),
            createButton({ label: 'Next', variant: 'outline', disabled: !data.hasNext, onClick: () => void go({ ...filters, page: data.page + 1 }) }));
        if (!data.rows.length) {
            const filtered = Boolean(filters.search || filters.page > 1 || filters.includeArchived);
            results.replaceChildren(createEmptyState({ title: filtered ? 'No matching clients' : 'No clients yet', message: filtered ? 'Try another search or clear the filters.' : 'Clients added to this agency will appear here.',
                action: filtered ? createButton({ label: 'Clear filters', variant: 'outline', onClick: () => void reset() }) : null }), pager);
            return;
        }
        const table = createTable({ caption: 'Agency clients', rows: data.rows, columns: [
            { label: 'Client', rowHeader: true, render: row => el('div', { className: 'cf-client-cell' },
                el('a', { className: 'cf-client-name', text: row.name, attrs: { href: clientLink(context, 'client-detail', row.id) } }),
                row.description && el('span', { className: 'cf-client-excerpt', text: row.description.length > 120 ? row.description.slice(0, 120) + '…' : row.description })) },
            { label: 'Status', render: row => createBadge({ label: row.is_archived ? 'Archived' : 'Active', tone: row.is_archived ? 'neutral' : 'success' }) },
            { label: 'Updated', render: row => clientDateLabel(row.updated_at) },
            { label: 'Actions', render: row => el('a', { className: 'cf-page-link', text: 'View', attrs: { href: clientLink(context, 'client-detail', row.id), 'aria-label': 'View ' + row.name } }) }
        ] });
        results.replaceChildren(table, pager);
    }
    async function load() {
        if (!access.active()) return;
        summary.textContent = '';
        results.replaceChildren(createSpinner({ label: 'Loading clients…' }));
        try {
            await scope.runLatest('clients', signal => clientApi.list(workspaceId, filters, { signal }), render);
        } catch (error) {
            if (!access.active()) return;
            results.replaceChildren(createAlert({ tone: 'danger', message: clientError(error, { list: true }).message }),
                el('div', { className: 'cf-page-actions' }, createButton({ label: 'Try again', variant: 'outline', onClick: () => void load() }),
                    filters.page > 1 && createButton({ label: 'First page', variant: 'outline', onClick: () => void go({ ...filters, page: 1 }) })));
        }
    }
    root.replaceChildren(el('div', { className: 'cf-page cf-client-page' },
        pageHeading({ title: 'Clients', description: 'Manage the clients your agency works with.', actions: add() }),
        el('section', { className: 'cf-page-card' }, form, summary, results)));
    void load();
}
