import { el } from '../../utils/ui-dom.js';
import { createAlert } from '../../components/ui.js';
import { createWorkspaceList } from '../../components/navigation/workspace-list.js';
import { createAgencyAccessLayout } from '../../components/layouts/agency-access-layout.js';
import { safeAgencyReturnPath } from '../../guards/agency-guard.js';

export function mount(context) {
    const { root, scope, workspace, navigate, query, resolve } = context;
    const next = safeAgencyReturnPath(query.get('next'), resolve);
    const feedback = el('div', { attrs: { 'aria-live': 'polite' } });
    let busy = false;
    const list = createWorkspaceList({ ...context, showDetails: false, selectAgency: async id => {
        if (busy || !scope.active()) return;
        busy = true;
        feedback.replaceChildren();
        try {
            // No feature page remains mounted while switching agencies.
            const result = await workspace.select(id, { recheck: true, notify: false, signal: scope.signal });
            if (!scope.active()) return;
            if (result.status === 'ready') await navigate(next, { replace: true });
            else feedback.replaceChildren(createAlert({ tone: 'danger', message: 'Agency access could not be verified. Choose another agency or try again.' }));
        } finally { busy = false; }
    }});
    root.replaceChildren(createAgencyAccessLayout(context, {
        title: 'Choose your agency', description: 'Your account belongs to more than one agency. Choose where to work.', content: el('div', {}, feedback, list),
        footer: [el('a', { text: 'Join via invitation', attrs: { href: '/invitations/accept' } }), el('a', { text: 'Check agency access', attrs: { href: '/' } })]
    }));
}
