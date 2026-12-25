import { el } from '../../utils/ui-dom.js';
import { createAlert, createBadge, createButton, createConfirmDialog, createSpinner, setButtonLoading, setButtonDisabled } from '../../components/ui.js';
import { pageHeading } from '../../components/layouts/page-layout.js';
import { clientApi } from '../../services/clients.js';
import { clientDateLabel, clientError } from '../../utils/client-data.js';
import { bindClientContext } from './client-context.js';
import { clientAction, clientLink } from './client-links.js';

export function mount(context) {
    const { root } = context;
    const access = bindClientContext(context);
    const { scope, workspaceId, canManage } = access;
    const id = context.params.clientId;
    const back = clientLink(context, 'clients');
    const heading = el('div');
    const body = el('div', { className: 'cf-client-detail-body' });
    const feedback = el('div', { attrs: { 'aria-live': 'polite' } });
    let busy = false;
    root.replaceChildren(el('div', { className: 'cf-page cf-client-page' }, heading, feedback, body));
    const setHeading = (title, state) => heading.replaceChildren(pageHeading({ title, actions: [clientAction('Back to clients', back),
        state && clientAction('View campaigns', context.link('campaigns', { query: { client_id: state.id } })),
        canManage && state && !state.is_archived && clientAction('Edit client', clientLink(context, 'client-edit', id), 'primary')] }));
    async function mutate(record, button) {
        if (busy || !access.active()) return;
        busy = true;
        const restoring = record.is_archived;
        const dialog = createConfirmDialog({ title: restoring ? 'Restore client?' : 'Archive client?',
            message: restoring ? 'This client will return to the active client list.' : 'Archiving hides this client from the active list without deleting its history. Active campaigns or approvals may prevent this action.',
            confirmLabel: restoring ? 'Restore client' : 'Archive client', danger: !restoring });
        document.body.append(dialog.element);
        const untrack = scope.onCleanup(() => dialog.destroy());
        try {
            if (!await dialog.open() || !access.active()) return;
            feedback.replaceChildren(); setButtonLoading(button, true);
            if (restoring) {
                const result = await clientApi.restore(workspaceId, id, { signal: scope.signal });
                if (!access.active()) return;
                render(result);
                feedback.replaceChildren(createAlert({ tone: 'success', message: 'Client restored.' }));
            } else {
                await clientApi.archive(workspaceId, id, { signal: scope.signal });
                if (!access.active()) return;
                await load({ tone: 'success', message: 'Client archived.' });
            }
        } catch (error) {
            if (!access.active()) return;
            const info = clientError(error, { mutation: true });
            if (info.uncertain || error?.status === 403 || error?.status === 404) {
                // Do not keep stale action controls on screen after an ambiguous or denied mutation.
                setHeading('Client details');
                body.replaceChildren(el('section', { className: 'cf-page-card' }, createButton({ label: 'Check current client', variant: 'outline', onClick: () => void load() })));
                setButtonDisabled(button, true);
            }
            feedback.replaceChildren(createAlert({ tone: 'danger', message: info.message }));
        } finally {
            untrack(); dialog.destroy(); busy = false;
            if (access.active()) setButtonLoading(button, false);
        }
    }
    function render(record) {
        if (!access.active()) return;
        setHeading(record.name, record);
        const status = createBadge({ label: record.is_archived ? 'Archived' : 'Active', tone: record.is_archived ? 'neutral' : 'success' });
        const meta = [['Created', clientDateLabel(record.created_at)], ['Last updated', clientDateLabel(record.updated_at)]];
        if (record.is_archived) meta.push(['Archived on', clientDateLabel(record.archived_at)]);
        const overview = el('section', { className: 'cf-page-card' },
            el('div', { className: 'cf-client-overview-heading' }, el('h2', { text: 'Client information' }), status),
            el('div', { className: 'cf-client-description' }, el('h3', { text: 'Description' }), el('p', { className: record.description ? 'cf-client-notes' : 'cf-muted', text: record.description || 'No description provided.' })),
            el('dl', { className: 'cf-client-metadata' }, meta.map(([label, value]) => el('div', {}, el('dt', { text: label }), el('dd', { text: value })))));
        const management = canManage && el('section', { className: 'cf-page-card' }, el('h2', { text: record.is_archived ? 'Restore client' : 'Archive client' }),
            el('p', { className: 'cf-muted', text: record.is_archived ? 'Restore this client to resume managing its information.' : 'Hide this client from active lists while retaining its records.' }),
            el('div', { className: 'cf-page-actions' }, (() => {
                const button = createButton({ label: record.is_archived ? 'Restore client' : 'Archive client', variant: record.is_archived ? 'primary' : 'outline', onClick: () => void mutate(record, button) });
                return button;
            })()));
        body.replaceChildren(overview, ...(management ? [management] : []));
    }
    async function load(resultMessage = null) {
        if (!access.active()) return;
        setHeading('Client details'); feedback.replaceChildren();
        body.replaceChildren(createSpinner({ label: 'Loading client…' }));
        try {
            await scope.runLatest('client-details', signal => clientApi.detail(workspaceId, id, { signal }), record => {
                if (!access.active()) return;
                render(record);
                if (resultMessage) feedback.replaceChildren(createAlert(record.is_archived ? resultMessage : { tone: 'warning', message: 'The client is active. Check its current state.' }));
            });
        } catch (error) {
            if (access.active()) body.replaceChildren(el('section', { className: 'cf-page-card' }, createAlert({ tone: 'danger', message: clientError(error).message }),
                createButton({ label: 'Try again', variant: 'outline', onClick: () => void load() })));
        }
    }
    void load();
}
