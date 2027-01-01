import { el } from '../../utils/ui-dom.js';
import { pageHeading } from '../../components/layouts/page-layout.js';
import { clientApi } from '../../services/clients.js';
import { bindClientContext } from './client-context.js';
import { createClientForm } from './client-form.js';
import { clientAction, clientLink } from './client-links.js';

export function mount(context) {
    const access = bindClientContext(context, { manage: true });
    const back = clientLink(context, 'clients');
    const form = createClientForm({ access, submitLabel: 'Create client', cancel: clientAction('Cancel', back), onSubmit: async values => {
        const result = await clientApi.create(access.workspaceId, values, { signal: access.scope.signal });
        if (access.active()) await context.navigate(clientLink(context, 'client-detail', result.id), { replace: true });
    } });
    context.root.replaceChildren(el('div', { className: 'cf-page cf-client-page' },
        pageHeading({ title: 'New client', description: 'Add a client to your agency.', actions: clientAction('Back to clients', back) }),
        el('section', { className: 'cf-page-card cf-client-form-card' }, form)));
}
