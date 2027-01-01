import { el } from '../../utils/ui-dom.js';
import { createAlert, createButton, createSpinner } from '../../components/ui.js';
import { pageHeading } from '../../components/layouts/page-layout.js';
import { clientApi } from '../../services/clients.js';
import { clientError } from '../../utils/client-data.js';
import { bindClientContext } from './client-context.js';
import { createClientForm } from './client-form.js';
import { clientAction, clientLink } from './client-links.js';

export function mount(context) {
    const access = bindClientContext(context, { manage: true });
    const id = context.params.clientId;
    const back = clientLink(context, 'client-detail', id);
    const body = el('section', { className: 'cf-page-card cf-client-form-card' });
    context.root.replaceChildren(el('div', { className: 'cf-page cf-client-page' },
        pageHeading({ title: 'Edit client', actions: clientAction('Back to details', back) }), body));
    async function load() {
        if (!access.active()) return;
        body.replaceChildren(createSpinner({ label: 'Loading client…' }));
        try {
            await access.scope.runLatest('edit-client', signal => clientApi.detail(access.workspaceId, id, { signal }), data => {
                if (!access.active()) return;
                if (data.is_archived) {
                    body.replaceChildren(createAlert({ tone: 'warning', message: 'Restore this client before editing its information.' }), clientAction('View client', back));
                    return;
                }
                const form = createClientForm({ access, initial: data, submitLabel: 'Save changes', cancel: clientAction('Cancel', back), onSubmit: async values => {
                    await clientApi.update(access.workspaceId, id, values, { signal: access.scope.signal });
                    if (access.active()) await context.navigate(back, { replace: true });
                } });
                body.replaceChildren(form);
            });
        } catch (error) {
            if (access.active()) body.replaceChildren(createAlert({ tone: 'danger', message: clientError(error).message }), createButton({ label: 'Try again', variant: 'outline', onClick: () => void load() }));
        }
    }
    void load();
}
