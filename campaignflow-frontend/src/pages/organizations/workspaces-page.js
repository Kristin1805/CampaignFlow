import { el } from '../../utils/ui-dom.js';
import { pageHeading } from '../../components/layouts/page-layout.js';
import { createWorkspaceList } from '../../components/navigation/workspace-list.js';
import { createButton } from '../../components/ui.js';
import { workspaceContextCard } from '../shared/workspace-context.js';

export function mount(context) {
    const { root, workspace } = context;
    const list = createWorkspaceList(context);
    root.replaceChildren(el('div', { className: 'cf-page' },
        pageHeading({ title: 'Workspaces', description: 'Choose a workspace from your verified memberships.',
            actions: createButton({ label: 'Refresh workspaces', variant: 'outline', onClick: () => void workspace.load(1, { force: true }) }) }),
        el('div', { className: 'cf-workspace-page-grid' },
            el('section', { className: 'cf-page-card' }, el('h2', { text: 'Your workspaces' }), list),
            workspaceContextCard(context))));
    if (['idle', 'error'].includes(workspace.getDirectory().status)) void workspace.load(1);
}
