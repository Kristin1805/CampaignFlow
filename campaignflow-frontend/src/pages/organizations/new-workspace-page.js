import { el } from '../../utils/ui-dom.js';
import { createAlert, createButton, setButtonLoading } from '../../components/ui.js';
import { createAgencyAccessLayout } from '../../components/layouts/agency-access-layout.js';
import { createOrganizationForm } from './organization-form.js';
import { organizationApi } from '../../services/organizations.js';
import { checkedWorkspace } from '../../utils/organization-data.js';
import { safeAgencyReturnPath } from '../../guards/agency-guard.js';

export function mount(context) {
    const { root, scope, workspace, navigate, query, resolve } = context;
    const next = safeAgencyReturnPath(query.get('next'), resolve);
    const status = el('div', { attrs: { 'aria-live': 'polite' } });
    const form = createOrganizationForm({ scope, submitLabel: 'Create agency', onSubmit: async values => {
        status.replaceChildren();
        // Recheck before creating so an existing membership is not treated as a new customer.
        const check = await workspace.load(1, { force: true });
        if (!scope.active()) return;
        if (check.status !== 'ready') {
            status.replaceChildren(createAlert({ tone: 'danger', message: 'Your agency access could not be verified. No creation request was sent. Try again.' }));
            return;
        }
        if (workspace.getDirectory().count > 0) { await navigate(next, { replace: true }); return; }
        // Drop the zero-membership cache even if the mutation's result is ambiguous.
        workspace.invalidateDirectory();
        checkedWorkspace(await organizationApi.create(values, { signal: scope.signal }));
        if (!scope.active()) return;
        workspace.invalidateDirectory();
        await navigate(next, { replace: true });
    }});
    const checkAccess = createButton({ label: 'Check existing access', variant: 'ghost' });
    let checking = false;
    scope.listen(checkAccess, 'click', async () => {
        if (checking || !scope.active()) return;
        checking = true; setButtonLoading(checkAccess, true); status.replaceChildren();
        try {
            const result = await workspace.load(1, { force: true });
            if (!scope.active()) return;
            if (result.status !== 'ready') status.replaceChildren(createAlert({ tone: 'danger', message: 'Agency access could not be verified. Try again.' }));
            else if (workspace.getDirectory().count > 0) await navigate(next, { replace: true });
            else status.replaceChildren(createAlert({ tone: 'info', message: 'No existing agency membership was found.' }));
        } finally { scope.commit(() => { checking = false; setButtonLoading(checkAccess, false); }); }
    });
    root.replaceChildren(createAgencyAccessLayout(context, {
        title: 'Set up your agency', description: 'Create your agency account to manage your clients, campaigns and team.',
        content: el('div', {}, status, form),
        footer: [el('p', {}, 'Already have an agency? ', el('a', { text: 'Join via invitation', attrs: { href: '/invitations/accept' } })),
            checkAccess]
    }));
}
